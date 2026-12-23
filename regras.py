"""Regras do amigolivro. Tudo aqui é puro: sem rede, sem disco, sem Streamlit.

O estado inteiro é um dicionário que vira JSON:

    {"versao": 1,
     "participantes": {chave: {"nome", "pin", "generos", "livros", "recado"}},
     "sorteio": None | "<pares embaralhados>"}

As funções alteram o estado recebido e levantam ErroDeRegra, com a mensagem já
pronta para a tela, quando a mudança não pode acontecer.
"""
import base64
import hashlib
import hmac
import json
import random
import re
import secrets
import time
import unicodedata

# Gêneros por grupo. Os 22 nomes da primeira versão continuam aqui, com a mesma
# grafia, porque já estão gravados nos pedidos de quem se cadastrou antes.
GRUPOS = {
    "Romance": (
        "Romance", "Romance contemporâneo", "Romance de época", "Comédia romântica", "Dark romance",
        "Romantasia",
        "Romance LGBTQIA+", "Romance esportivo", "Romance sobrenatural",
    ),
    "Fantasia e ficção científica": (
        "Fantasia", "Alta fantasia", "Fantasia urbana", "Fantasia sombria", "Ficção científica", "Distopia",
        "Cyberpunk", "Pós-apocalíptico", "Viagem no tempo",
        "Mitologia e releituras", "Fantasia aconchegante", "Ópera espacial", "Afrofuturismo",
    ),
    "Suspense, mistério e terror": (
        "Suspense e thriller", "Suspense psicológico", "Mistério e policial", "Mistério aconchegante",
        "True crime", "Terror", "Terror gótico", "Sobrenatural",
        "Detetive clássico", "Noir", "Espionagem", "Dark academia",
    ),
    "Literatura e clássicos": (
        "Clássicos", "Clássicos brasileiros", "Literatura brasileira", "Literatura latino-americana",
        "Literatura africana e afro-brasileira", "Literatura japonesa e coreana", "Ficção literária",
        "Ficção histórica", "Realismo mágico", "Drama familiar",
        "Literatura portuguesa", "Literatura russa", "Literatura indígena", "Autoficção",
    ),
    "Leves e jovens": (
        "Jovem adulto", "New adult", "Infantojuvenil", "Ficção de conforto", "Humor",
        "Aventura", "Fábulas e contos de fadas",
    ),
    "Poesia, contos e teatro": (
        "Poesia", "Contos e crônicas", "Teatro",
        "Poesia contemporânea", "Cordel",
    ),
    "Quadrinhos": (
        "HQ e graphic novel", "Mangá", "Manhwa e webtoon",
        "Super-heróis", "Tirinhas", "Quadrinhos brasileiros", "Light novel",
    ),
    "Vida real": (
        "Não ficção", "Biografia e memórias", "História", "Filosofia", "Psicologia", "Ciência e divulgação",
        "Autoajuda", "Negócios e finanças", "Ensaios", "Feminismo e sociedade", "Viagem", "Gastronomia",
        "Espiritualidade", "Arte e design",
        "Jornalismo e reportagem", "Cartas e diários", "Natureza e meio ambiente", "Esportes",
        "Música e cultura pop", "Hobbies e faça você mesmo",
    ),
}
GENEROS = tuple(genero for generos in GRUPOS.values() for genero in generos)
MAX_LIVROS = 6
MAX_RECADO = 280
MAX_NOME = 30
MIN_PARTICIPANTES = 3
MAX_SESSOES = 5
_ITERACOES = 100_000
_FONTES = ("openlibrary", "google", "manual")


class ErroDeRegra(ValueError):
    """A mudança pedida não pode acontecer; a mensagem vai direto para a tela."""


def estado_inicial():
    return {"versao": 1, "participantes": {}, "sorteio": None}


def chave(nome):
    """Identificador de uma pessoa: 'Ána  LAURA' e 'ana laura' são a mesma."""
    decomposto = unicodedata.normalize("NFKD", nome)
    sem_acento = "".join(c for c in decomposto if not unicodedata.combining(c))
    return " ".join(sem_acento.casefold().split())


# --- cadastro e PIN ---------------------------------------------------------

def _participante(estado, quem):
    try:
        return estado["participantes"][quem]
    except KeyError:
        raise ErroDeRegra("Não achei esse cadastro. Entre de novo.") from None


def _validar_pin(pin):
    if not re.fullmatch(r"[0-9]{4}", pin or ""):
        raise ErroDeRegra("O PIN precisa ter exatamente 4 números.")


def _hash_do_pin(pin, sal):
    resumo = hashlib.pbkdf2_hmac("sha256", pin.encode(), sal, _ITERACOES)
    return f"pbkdf2${sal.hex()}${resumo.hex()}"


def cadastrar(estado, nome, pin):
    if sorteio_feito(estado):
        raise ErroDeRegra("O sorteio já foi feito. Fale com quem organiza para entrar.")
    nome = " ".join((nome or "").split())
    quem = chave(nome)
    if not quem:
        raise ErroDeRegra("Escreva seu nome.")
    if len(nome) > MAX_NOME:
        raise ErroDeRegra(f"O nome pode ter até {MAX_NOME} letras.")
    _validar_pin(pin)
    if quem in estado["participantes"]:
        raise ErroDeRegra(
            "Já tem alguém com esse nome. Se for você, entre com seu PIN; "
            "se for outra pessoa, use nome e sobrenome."
        )
    estado["participantes"][quem] = {
        "nome": nome,
        "pin": _hash_do_pin(pin, secrets.token_bytes(16)),
        "generos": [],
        "livros": [],
        "recado": "",
        "sessoes": [],
    }
    return quem


def conferir_pin(estado, quem, pin):
    gravado = estado["participantes"].get(quem, {}).get("pin")
    if not isinstance(gravado, str) or not isinstance(pin, str):
        return False
    try:
        sal = bytes.fromhex(gravado.split("$")[1])
    except (IndexError, ValueError):  # o arquivo de dados foi editado à mão
        return False
    return hmac.compare_digest(gravado, _hash_do_pin(pin, sal))


def precisa_de_pin(estado, quem):
    """True quando o organizador zerou o PIN e a pessoa ainda não criou outro."""
    return _participante(estado, quem)["pin"] is None


def definir_pin(estado, quem, pin):
    participante = _participante(estado, quem)
    if participante["pin"] is not None:
        raise ErroDeRegra("Esse cadastro já tem PIN. Peça para quem organiza redefinir.")
    _validar_pin(pin)
    participante["pin"] = _hash_do_pin(pin, secrets.token_bytes(16))


def redefinir_pin(estado, quem):
    participante = _participante(estado, quem)
    participante["pin"] = None
    participante["sessoes"] = []  # quem estava lembrado em algum aparelho precisa entrar de novo


# --- sessão lembrada pelo navegador -----------------------------------------
# O navegador guarda um token; aqui fica só o resumo dele, como uma senha.

def _resumo(token):
    return hashlib.sha256(token.encode()).hexdigest()


def abrir_sessao(estado, quem):
    """Cria um token para este aparelho continuar dentro depois de recarregar ou reiniciar."""
    participante = _participante(estado, quem)
    token = secrets.token_urlsafe(24)
    sessoes = participante.setdefault("sessoes", [])
    sessoes.append(_resumo(token))
    del sessoes[:-MAX_SESSOES]
    return token


def quem_e(estado, token):
    if not isinstance(token, str) or not token:
        return None
    resumo = _resumo(token)
    for quem, participante in estado["participantes"].items():
        if any(hmac.compare_digest(resumo, guardado) for guardado in participante.get("sessoes", [])):
            return quem
    return None


def fechar_sessao(estado, quem, token):
    participante = _participante(estado, quem)
    resumo = _resumo(token) if isinstance(token, str) else None
    participante["sessoes"] = [s for s in participante.get("sessoes", []) if s != resumo]


def remover_participante(estado, quem):
    if sorteio_feito(estado):
        raise ErroDeRegra("Depois do sorteio não dá para remover ninguém. Desfaça o sorteio antes.")
    _participante(estado, quem)
    del estado["participantes"][quem]


# --- pedido -----------------------------------------------------------------

def procurar_generos(texto):
    """Gêneros cujo nome contém o texto, sem ligar para acento ou maiúscula."""
    procurado = chave(texto or "")
    return [genero for genero in GENEROS if procurado and procurado in chave(genero)]


def salvar_pedido(estado, quem, generos, recado):
    participante = _participante(estado, quem)
    desconhecidos = [g for g in generos if g not in GENEROS]
    if desconhecidos:
        raise ErroDeRegra(f"Gênero desconhecido: {desconhecidos[0]}.")
    recado = (recado or "").strip()
    if len(recado) > MAX_RECADO:
        raise ErroDeRegra(f"O recado pode ter até {MAX_RECADO} caracteres.")
    participante["generos"] = [g for g in GENEROS if g in generos]
    participante["recado"] = recado


def _texto(valor, limite):
    return " ".join(str(valor or "").split())[:limite]


def _so_https(valor):
    return valor if isinstance(valor, str) and valor.startswith("https://") else None


def adicionar_livro(estado, quem, livro):
    participante = _participante(estado, quem)
    titulo = _texto(livro.get("titulo"), 150)
    autor = _texto(livro.get("autor"), 100)
    if not titulo:
        raise ErroDeRegra("Escreva o título do livro.")
    for outro in participante["livros"]:
        if chave(outro["titulo"]) == chave(titulo) and chave(outro["autor"]) == chave(autor):
            raise ErroDeRegra("Esse livro já está na sua lista.")
    if len(participante["livros"]) >= MAX_LIVROS:
        raise ErroDeRegra(f"Cabem até {MAX_LIVROS} livros na lista. Tire um para colocar outro.")
    ano = livro.get("ano")
    fonte = livro.get("fonte")
    participante["livros"].append(
        {
            "titulo": titulo,
            "autor": autor,
            "ano": ano if isinstance(ano, int) and not isinstance(ano, bool) else None,
            "capa": _so_https(livro.get("capa")),
            "link": _so_https(livro.get("link")),
            "fonte": fonte if fonte in _FONTES else "manual",
        }
    )


def remover_livro(estado, quem, indice):
    livros = _participante(estado, quem)["livros"]
    if not 0 <= indice < len(livros):
        raise ErroDeRegra("Esse livro não está mais na lista.")
    del livros[indice]


def pedido_preenchido(participante):
    return bool(participante["generos"] or participante["livros"] or participante["recado"])


# --- sorteio ----------------------------------------------------------------

def sortear(chaves, rng=None):
    """Roda única: embaralha e cada pessoa tira a seguinte; a última tira a primeira."""
    if len(chaves) < MIN_PARTICIPANTES:
        raise ErroDeRegra(f"Precisa de pelo menos {MIN_PARTICIPANTES} pessoas para sortear.")
    ordem = list(chaves)
    (rng or random.SystemRandom()).shuffle(ordem)
    return {quem: ordem[(i + 1) % len(ordem)] for i, quem in enumerate(ordem)}


def embaralhar(pares):
    """Não é criptografia: é só para ninguém ler os pares sem querer ao abrir os dados."""
    return base64.b64encode(json.dumps(pares).encode()).decode()


def desembaralhar(texto):
    return json.loads(base64.b64decode(texto))


def sorteio_feito(estado):
    return estado["sorteio"] is not None


def fazer_sorteio(estado, rng=None):
    if sorteio_feito(estado):
        raise ErroDeRegra("O sorteio já foi feito.")
    estado["sorteio"] = embaralhar(sortear(list(estado["participantes"]), rng))


def desfazer_sorteio(estado):
    estado["sorteio"] = None


def quem_tirei(estado, quem):
    if not sorteio_feito(estado):
        return None
    return desembaralhar(estado["sorteio"]).get(quem)


# --- limite de tentativas ---------------------------------------------------

class Tentativas:
    """Trava um nome por `espera` segundos depois de `limite` erros seguidos de PIN."""

    def __init__(self, limite=5, espera=60.0, relogio=time.monotonic):
        self._limite = limite
        self._espera = espera
        self._relogio = relogio
        self._erros = {}  # quem -> (quantos erros seguidos, instante do último)

    def bloqueado(self, quem):
        """Segundos que faltam para liberar; 0 quando está liberado."""
        quantos, ultimo = self._erros.get(quem, (0, 0.0))
        if quantos < self._limite:
            return 0
        resta = ultimo + self._espera - self._relogio()
        if resta <= 0:
            del self._erros[quem]
            return 0
        return resta

    def errou(self, quem):
        quantos, _ = self._erros.get(quem, (0, 0.0))
        self._erros[quem] = (quantos + 1, self._relogio())

    def acertou(self, quem):
        self._erros.pop(quem, None)
