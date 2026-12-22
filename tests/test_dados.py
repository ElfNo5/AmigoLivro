"""Persistência: arquivo local, Gist e a camada Dados (memória + trava + gravação)."""
import json
import threading
import time

import pytest
import requests

import dados
import regras
from dados import ErroDeDados
from regras import ErroDeRegra

URL = "https://api.github.com/gists/abc123"


class Resposta:
    def __init__(self, status_code=200, corpo=None, json_quebrado=False):
        self.status_code = status_code
        self._corpo = corpo if corpo is not None else {}
        self._json_quebrado = json_quebrado
        self.text = "<html>erro</html>" if json_quebrado else json.dumps(self._corpo)

    def json(self):
        if self._json_quebrado:
            raise ValueError("não é JSON")
        return self._corpo


class SessaoFalsa:
    """No lugar do requests: guarda cada chamada e devolve (ou levanta) o combinado."""

    def __init__(self, get=None, patch=None):
        self._respostas = {"get": get, "patch": patch}
        self.chamadas = []

    def get(self, url, **kwargs):
        return self._chamar("get", url, kwargs)

    def patch(self, url, **kwargs):
        return self._chamar("patch", url, kwargs)

    def _chamar(self, metodo, url, kwargs):
        self.chamadas.append((metodo, url, kwargs))
        resposta = self._respostas[metodo]
        if isinstance(resposta, Exception):
            raise resposta
        return resposta


def gist_com(conteudo, arquivo="amigolivro.json"):
    """Resposta de GET /gists/{id} no formato da API do GitHub."""
    return {
        "url": URL,
        "id": "abc123",
        "public": False,
        "description": "dados do amigolivro",
        "files": {
            arquivo: {
                "filename": arquivo,
                "type": "application/json",
                "language": "JSON",
                "raw_url": f"https://gist.githubusercontent.com/leo/abc123/raw/0/{arquivo}",
                "size": len(conteudo),
                "truncated": False,
                "content": conteudo,
                "encoding": "utf-8",
            }
        },
        "truncated": False,
    }


class BackendQueFalha:
    """Carrega normalmente, mas a gravação falha enquanto `fora_do_ar` for True."""

    nome = "falso"

    def __init__(self):
        self.texto = None
        self.fora_do_ar = True

    def carregar(self):
        return self.texto

    def salvar(self, texto):
        if self.fora_do_ar:
            raise ErroDeDados("GitHub fora do ar")
        self.texto = texto


class ArquivoLento(dados.Arquivo):
    """Abre a janela em que duas gravações sem trava se atropelariam."""

    def salvar(self, texto):
        time.sleep(0.01)
        super().salvar(texto)


# --- Arquivo ----------------------------------------------------------------

def test_arquivo_vai_e_volta(tmp_path):
    arquivo = dados.Arquivo(tmp_path / "dados.json")

    arquivo.salvar('{"nome": "Ána"}')

    assert dados.Arquivo(tmp_path / "dados.json").carregar() == '{"nome": "Ána"}'


def test_arquivo_inexistente_devolve_none(tmp_path):
    assert dados.Arquivo(tmp_path / "nao_existe.json").carregar() is None


# --- Gist -------------------------------------------------------------------

def test_gist_carrega_o_conteudo_do_arquivo():
    sessao = SessaoFalsa(get=Resposta(200, gist_com('{"versao": 1}')))

    conteudo = dados.Gist("meu-token", "abc123", sessao).carregar()

    assert conteudo == '{"versao": 1}'
    metodo, url, kwargs = sessao.chamadas[0]
    assert (metodo, url) == ("get", URL)
    assert kwargs["headers"]["Authorization"] == "Bearer meu-token"
    assert kwargs["timeout"] > 0  # sem timeout, um GitHub lento trava a tela de todo mundo


def test_gist_sem_o_arquivo_devolve_none():
    sessao = SessaoFalsa(get=Resposta(200, gist_com("oi", arquivo="outro.txt")))

    assert dados.Gist("meu-token", "abc123", sessao).carregar() is None


def test_gist_salva_com_patch():
    sessao = SessaoFalsa(patch=Resposta(200, gist_com('{"a": 1}')))

    dados.Gist("meu-token", "abc123", sessao).salvar('{"a": 1}')

    metodo, url, kwargs = sessao.chamadas[0]
    assert (metodo, url) == ("patch", URL)
    assert kwargs["json"] == {"files": {"amigolivro.json": {"content": '{"a": 1}'}}}
    assert kwargs["headers"]["Authorization"] == "Bearer meu-token"
    assert kwargs["timeout"] > 0


@pytest.mark.parametrize("status", [401, 403])
@pytest.mark.parametrize("metodo", ["carregar", "salvar"])
def test_gist_token_recusado_aponta_para_o_token(status, metodo):
    gist = dados.Gist("meu-token", "abc123", SessaoFalsa(get=Resposta(status), patch=Resposta(status)))

    with pytest.raises(ErroDeDados) as erro:
        gist.carregar() if metodo == "carregar" else gist.salvar("{}")

    assert "GITHUB_TOKEN" in str(erro.value)
    assert "meu-token" not in str(erro.value)


@pytest.mark.parametrize("metodo", ["carregar", "salvar"])
def test_gist_nao_encontrado_aponta_para_o_gist_id(metodo):
    gist = dados.Gist("meu-token", "abc123", SessaoFalsa(get=Resposta(404), patch=Resposta(404)))

    with pytest.raises(ErroDeDados) as erro:
        gist.carregar() if metodo == "carregar" else gist.salvar("{}")

    assert "GIST_ID" in str(erro.value)


@pytest.mark.parametrize(
    "resposta",
    [
        Resposta(500),
        Resposta(422),
        Resposta(200, json_quebrado=True),
        Resposta(200, {"message": "sem a chave files"}),
        requests.ConnectionError("sem rede"),
        requests.Timeout("demorou"),
    ],
)
def test_gist_outras_falhas_viram_erro_de_dados(resposta):
    gist = dados.Gist("meu-token", "abc123", SessaoFalsa(get=resposta, patch=resposta))

    with pytest.raises(ErroDeDados):
        gist.carregar()


@pytest.mark.parametrize("resposta", [Resposta(500), Resposta(422), requests.ConnectionError("sem rede")])
def test_gist_falha_ao_salvar_vira_erro_de_dados(resposta):
    gist = dados.Gist("meu-token", "abc123", SessaoFalsa(patch=resposta))

    with pytest.raises(ErroDeDados):
        gist.salvar("{}")


# --- Dados ------------------------------------------------------------------

@pytest.mark.parametrize("texto", [None, "", "  \n", "{}"])
def test_dados_comeca_vazio(tmp_path, texto):
    caminho = tmp_path / "dados.json"
    if texto is not None:
        caminho.write_text(texto, encoding="utf-8")

    estado = dados.Dados(dados.Arquivo(caminho)).ler()

    assert estado == {"versao": 1, "participantes": {}, "sorteio": None}


def test_dados_completa_chaves_ausentes(tmp_path):
    caminho = tmp_path / "dados.json"
    caminho.write_text('{"participantes": {"bia": {"nome": "Bia"}}}', encoding="utf-8")

    estado = dados.Dados(dados.Arquivo(caminho)).ler()

    assert estado == {"versao": 1, "participantes": {"bia": {"nome": "Bia"}}, "sorteio": None}


def test_alterar_grava_e_devolve_o_resultado(tmp_path):
    caminho = tmp_path / "dados.json"
    banco = dados.Dados(dados.Arquivo(caminho))

    quem = banco.alterar(lambda estado: regras.cadastrar(estado, "Bia", "1234"))

    assert quem == "bia"
    assert banco.ler()["participantes"]["bia"]["nome"] == "Bia"
    # depois de um reinício (outro Dados, mesmo arquivo) a Bia continua lá
    depois_do_reinicio = dados.Dados(dados.Arquivo(caminho)).ler()
    assert depois_do_reinicio["participantes"]["bia"]["nome"] == "Bia"


def test_ler_devolve_copia(tmp_path):
    banco = dados.Dados(dados.Arquivo(tmp_path / "dados.json"))
    banco.alterar(lambda estado: regras.cadastrar(estado, "Bia", "1234"))

    copia = banco.ler()
    copia["participantes"]["bia"]["nome"] = "Outra"
    del copia["sorteio"]

    assert banco.ler()["participantes"]["bia"]["nome"] == "Bia"
    assert banco.ler()["sorteio"] is None


def test_erro_de_regra_nao_grava_nem_deixa_resto(tmp_path):
    caminho = tmp_path / "dados.json"
    banco = dados.Dados(dados.Arquivo(caminho))

    def cadastra_e_depois_falha(estado):
        regras.cadastrar(estado, "Bia", "1234")
        regras.cadastrar(estado, "Bia", "1234")  # nome repetido

    with pytest.raises(ErroDeRegra):
        banco.alterar(cadastra_e_depois_falha)

    assert banco.ler()["participantes"] == {}
    assert not caminho.exists()


def test_falha_ao_salvar_nao_muda_a_memoria():
    backend = BackendQueFalha()
    banco = dados.Dados(backend)

    with pytest.raises(ErroDeDados):
        banco.alterar(lambda estado: regras.cadastrar(estado, "Bia", "1234"))
    assert banco.ler()["participantes"] == {}

    backend.fora_do_ar = False
    banco.alterar(lambda estado: regras.cadastrar(estado, "Bia", "1234"))
    assert list(banco.ler()["participantes"]) == ["bia"]
    assert list(json.loads(backend.texto)["participantes"]) == ["bia"]


@pytest.mark.parametrize("texto", ["{quebrado", "[1, 2]", '"texto"'])
def test_json_ilegivel_nao_e_sobrescrito(tmp_path, texto):
    caminho = tmp_path / "dados.json"
    caminho.write_text(texto, encoding="utf-8")
    banco = dados.Dados(dados.Arquivo(caminho))

    with pytest.raises(ErroDeDados):
        banco.ler()
    with pytest.raises(ErroDeDados):
        banco.alterar(lambda estado: regras.cadastrar(estado, "Bia", "1234"))

    assert caminho.read_text(encoding="utf-8") == texto


def test_gravacoes_simultaneas_nao_se_perdem(tmp_path):
    caminho = tmp_path / "dados.json"
    banco = dados.Dados(ArquivoLento(caminho))

    def cadastrar(n):
        banco.alterar(lambda estado: regras.cadastrar(estado, f"Pessoa {n}", "1234"))

    threads = [threading.Thread(target=cadastrar, args=(n,)) for n in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(banco.ler()["participantes"]) == 20
    assert len(json.loads(caminho.read_text(encoding="utf-8"))["participantes"]) == 20
