"""Onde o estado mora: em memória enquanto o app está de pé, e numa cópia que sobrevive.

No Streamlit Community Cloud o disco volta ao estado do repositório a cada
reinício, então a cópia que sobrevive é um Gist. O backend de arquivo serve para
rodar no computador.
"""
import copy
import json
import os
import threading
from pathlib import Path

import requests

import regras

ARQUIVO_NO_GIST = "amigolivro.json"


class ErroDeDados(RuntimeError):
    """Não deu para ler ou gravar; a mensagem vai direto para a tela."""


class Arquivo:
    nome = "arquivo local"

    def __init__(self, caminho):
        self._caminho = Path(caminho)

    def carregar(self):
        try:
            return self._caminho.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None

    def salvar(self, texto):
        # grava ao lado e troca de uma vez, para uma queda no meio não corromper o arquivo
        temporario = self._caminho.with_name(self._caminho.name + ".tmp")
        temporario.write_text(texto, encoding="utf-8")
        os.replace(temporario, self._caminho)


class Gist:
    nome = "Gist"

    def __init__(self, token, gist_id, sessao=None):
        self._url = f"https://api.github.com/gists/{gist_id}"
        self._cabecalhos = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        self._sessao = sessao or requests

    def _pedir(self, metodo, **extras):
        try:
            resposta = getattr(self._sessao, metodo)(
                self._url, headers=self._cabecalhos, timeout=10, **extras
            )
        except requests.RequestException:
            raise ErroDeDados("Não consegui falar com o GitHub agora. Tente de novo em instantes.") from None
        if resposta.status_code in (401, 403):
            raise ErroDeDados(
                "O GitHub recusou o GITHUB_TOKEN. Confira se ele não venceu e se tem "
                "a permissão de Gists (leitura e escrita)."
            )
        if resposta.status_code == 404:
            raise ErroDeDados(
                "Não achei o Gist, ou o token não pode gravar nele. Confira o GIST_ID "
                "e a permissão de Gists do GITHUB_TOKEN."
            )
        if resposta.status_code != 200:
            raise ErroDeDados(
                f"O GitHub respondeu com erro {resposta.status_code}. Tente de novo em instantes."
            )
        try:
            return resposta.json()["files"]
        except (ValueError, KeyError, TypeError):
            raise ErroDeDados("O GitHub respondeu algo que não entendi. Tente de novo em instantes.") from None

    def carregar(self):
        arquivo = self._pedir("get").get(ARQUIVO_NO_GIST)
        # shortcut: ignora "truncated" (o GitHub só corta acima de 1 MB), rever se o JSON crescer muito
        return arquivo["content"] if arquivo else None

    def salvar(self, texto):
        self._pedir("patch", json={"files": {ARQUIVO_NO_GIST: {"content": texto}}})


class Dados:
    """Estado em memória + gravação no backend a cada mudança.

    O app roda num processo só, então a memória é a verdade enquanto ele está
    de pé; o backend só é lido na primeira vez. Cada mudança é gravada antes de
    valer, e a trava põe em fila as gravações de pessoas diferentes.
    """

    def __init__(self, backend):
        self.backend = backend
        self._trava = threading.Lock()
        self._estado = None

    def _carregado(self):
        if self._estado is None:
            texto = self.backend.carregar()
            estado = regras.estado_inicial()
            if texto and texto.strip():
                try:
                    lido = json.loads(texto)
                except ValueError:
                    lido = None
                if not isinstance(lido, dict):
                    raise ErroDeDados(
                        "O arquivo de dados está ilegível, então não mexi nele. "
                        "Conserte o JSON ou troque o conteúdo por {} para começar do zero."
                    )
                estado.update(lido)
            self._estado = estado
        return self._estado

    def ler(self):
        """Cópia do estado atual: quem lê pode mexer à vontade."""
        estado = self._estado
        if estado is None:
            with self._trava:
                estado = self._carregado()
        return copy.deepcopy(estado)

    def alterar(self, mudanca):
        """Aplica `mudanca(estado)` numa cópia, grava e só então faz valer."""
        with self._trava:
            novo = copy.deepcopy(self._carregado())
            resultado = mudanca(novo)
            self.backend.salvar(json.dumps(novo, ensure_ascii=False, indent=2))
            self._estado = novo
            return resultado
