"""Regras do amigolivro: cadastro, PIN, pedido e sorteio."""
import random

import pytest

import regras
from regras import ErroDeRegra


@pytest.fixture
def estado():
    return regras.estado_inicial()


def grupo(*nomes):
    """Estado com essas pessoas cadastradas, todas com PIN 1234."""
    estado = regras.estado_inicial()
    for nome in nomes:
        regras.cadastrar(estado, nome, "1234")
    return estado


def livro(titulo="Torto Arado", autor="Itamar Vieira Junior", **outros):
    return {
        "titulo": titulo,
        "autor": autor,
        "ano": 2019,
        "capa": "https://covers.openlibrary.org/b/id/1-M.jpg",
        "link": "https://openlibrary.org/works/OL1W",
        "fonte": "openlibrary",
        **outros,
    }


# --- cadastro e PIN ---------------------------------------------------------

def test_chave_ignora_acento_caixa_e_espacos():
    assert regras.chave("  Ána   LAURA ") == "ana laura"


def test_cadastrar_guarda_o_nome_limpo_e_devolve_a_chave(estado):
    quem = regras.cadastrar(estado, "  Bia   Souza ", "1234")

    assert quem == "bia souza"
    assert estado["participantes"]["bia souza"]["nome"] == "Bia Souza"


def test_pin_e_gravado_com_hash_e_sal(estado):
    regras.cadastrar(estado, "Bia", "1234")
    regras.cadastrar(estado, "Duda", "1234")

    bia = estado["participantes"]["bia"]["pin"]
    duda = estado["participantes"]["duda"]["pin"]
    assert bia.startswith("pbkdf2$") and duda.startswith("pbkdf2$")
    assert bia != duda  # mesmo PIN, sal diferente


@pytest.mark.parametrize("pin", ["123", "12345", "12a4", "", " 1234", "١٢٣٤"])
def test_pin_precisa_ter_quatro_digitos(estado, pin):
    with pytest.raises(ErroDeRegra):
        regras.cadastrar(estado, "Bia", pin)
    assert estado["participantes"] == {}


@pytest.mark.parametrize("nome", ["", "   ", "x" * 31])
def test_nome_vazio_ou_longo_demais(estado, nome):
    with pytest.raises(ErroDeRegra):
        regras.cadastrar(estado, nome, "1234")
    assert estado["participantes"] == {}


def test_nome_repetido_com_acento_e_caixa_diferentes(estado):
    regras.cadastrar(estado, "Ana", "1234")

    with pytest.raises(ErroDeRegra):
        regras.cadastrar(estado, " ána ", "9999")

    assert list(estado["participantes"]) == ["ana"]
    assert regras.conferir_pin(estado, "ana", "1234")  # o cadastro original fica intacto


def test_conferir_pin(estado):
    regras.cadastrar(estado, "Bia", "1234")

    assert regras.conferir_pin(estado, "bia", "1234") is True
    assert regras.conferir_pin(estado, "bia", "4321") is False
    assert regras.conferir_pin(estado, "ninguem", "1234") is False


@pytest.mark.parametrize("gravado", ["lixo", "pbkdf2$zz$zz", "pbkdf2$", "", 1234])
def test_pin_gravado_corrompido_nao_confere_nem_quebra(estado, gravado):
    regras.cadastrar(estado, "Bia", "1234")
    estado["participantes"]["bia"]["pin"] = gravado  # alguém editou o arquivo de dados à mão

    assert regras.conferir_pin(estado, "bia", "1234") is False


def test_pin_redefinido_deixa_de_valer_ate_ela_criar_outro(estado):
    regras.cadastrar(estado, "Bia", "1234")
    assert regras.precisa_de_pin(estado, "bia") is False

    regras.redefinir_pin(estado, "bia")
    assert regras.precisa_de_pin(estado, "bia") is True
    assert regras.conferir_pin(estado, "bia", "1234") is False

    regras.definir_pin(estado, "bia", "5678")
    assert regras.precisa_de_pin(estado, "bia") is False
    assert regras.conferir_pin(estado, "bia", "5678") is True
    assert regras.conferir_pin(estado, "bia", "1234") is False


def test_definir_pin_nao_troca_um_pin_que_esta_valendo(estado):
    regras.cadastrar(estado, "Bia", "1234")

    with pytest.raises(ErroDeRegra):
        regras.definir_pin(estado, "bia", "5678")

    assert regras.conferir_pin(estado, "bia", "1234") is True


def test_definir_pin_tambem_exige_quatro_digitos(estado):
    regras.cadastrar(estado, "Bia", "1234")
    regras.redefinir_pin(estado, "bia")

    with pytest.raises(ErroDeRegra):
        regras.definir_pin(estado, "bia", "12")

    assert regras.precisa_de_pin(estado, "bia") is True


def test_remover_participante(estado):
    regras.cadastrar(estado, "Bia", "1234")
    regras.cadastrar(estado, "Duda", "1234")

    regras.remover_participante(estado, "bia")

    assert list(estado["participantes"]) == ["duda"]


@pytest.mark.parametrize(
    "operacao",
    [
        lambda e: regras.salvar_pedido(e, "sumida", ["Fantasia"], ""),
        lambda e: regras.adicionar_livro(e, "sumida", livro()),
        lambda e: regras.remover_livro(e, "sumida", 0),
        lambda e: regras.redefinir_pin(e, "sumida"),
        lambda e: regras.remover_participante(e, "sumida"),
    ],
)
def test_operacao_com_cadastro_que_nao_existe(estado, operacao):
    with pytest.raises(ErroDeRegra):
        operacao(estado)


# --- pedido -----------------------------------------------------------------

def test_salvar_pedido_guarda_generos_e_recado(estado):
    regras.cadastrar(estado, "Bia", "1234")

    regras.salvar_pedido(estado, "bia", ["Fantasia", "Terror"], "  já tenho Duna  ")

    bia = estado["participantes"]["bia"]
    assert bia["generos"] == ["Fantasia", "Terror"]
    assert bia["recado"] == "já tenho Duna"


def test_salvar_pedido_recusa_genero_desconhecido(estado):
    regras.cadastrar(estado, "Bia", "1234")

    with pytest.raises(ErroDeRegra):
        regras.salvar_pedido(estado, "bia", ["Fantasia", "Culinária marciana"], "")

    assert estado["participantes"]["bia"]["generos"] == []


def test_recado_tem_limite_de_280_caracteres(estado):
    regras.cadastrar(estado, "Bia", "1234")

    regras.salvar_pedido(estado, "bia", [], "x" * 280)
    with pytest.raises(ErroDeRegra):
        regras.salvar_pedido(estado, "bia", [], "y" * 281)

    assert estado["participantes"]["bia"]["recado"] == "x" * 280


def test_adicionar_livro_guarda_os_campos(estado):
    regras.cadastrar(estado, "Bia", "1234")

    regras.adicionar_livro(estado, "bia", livro())

    assert estado["participantes"]["bia"]["livros"] == [
        {
            "titulo": "Torto Arado",
            "autor": "Itamar Vieira Junior",
            "ano": 2019,
            "capa": "https://covers.openlibrary.org/b/id/1-M.jpg",
            "link": "https://openlibrary.org/works/OL1W",
            "fonte": "openlibrary",
        }
    ]


def test_livro_digitado_a_mao_so_com_titulo(estado):
    regras.cadastrar(estado, "Bia", "1234")

    regras.adicionar_livro(estado, "bia", {"titulo": "  Capitães da Areia "})

    assert estado["participantes"]["bia"]["livros"] == [
        {"titulo": "Capitães da Areia", "autor": "", "ano": None, "capa": None, "link": None, "fonte": "manual"}
    ]


@pytest.mark.parametrize("titulo", ["", "   ", None])
def test_livro_sem_titulo_e_recusado(estado, titulo):
    regras.cadastrar(estado, "Bia", "1234")

    with pytest.raises(ErroDeRegra):
        regras.adicionar_livro(estado, "bia", {"titulo": titulo, "autor": "Alguém"})

    assert estado["participantes"]["bia"]["livros"] == []


def test_livro_repetido_e_recusado_mesmo_com_outra_caixa(estado):
    regras.cadastrar(estado, "Bia", "1234")
    regras.adicionar_livro(estado, "bia", livro())

    with pytest.raises(ErroDeRegra):
        regras.adicionar_livro(estado, "bia", livro(titulo="torto arado", autor="ITAMAR VIEIRA JUNIOR"))

    assert len(estado["participantes"]["bia"]["livros"]) == 1


def test_setimo_livro_e_recusado(estado):
    regras.cadastrar(estado, "Bia", "1234")
    for i in range(6):
        regras.adicionar_livro(estado, "bia", livro(titulo=f"Livro {i}"))

    with pytest.raises(ErroDeRegra):
        regras.adicionar_livro(estado, "bia", livro(titulo="Livro 6"))

    assert [l["titulo"] for l in estado["participantes"]["bia"]["livros"]] == [f"Livro {i}" for i in range(6)]


def test_livro_descarta_capa_e_link_que_nao_sao_https(estado):
    regras.cadastrar(estado, "Bia", "1234")

    regras.adicionar_livro(estado, "bia", livro(capa="javascript:alert(1)", link="http://exemplo.com/livro"))

    guardado = estado["participantes"]["bia"]["livros"][0]
    assert guardado["capa"] is None
    assert guardado["link"] is None


def test_remover_livro_tira_so_o_escolhido(estado):
    regras.cadastrar(estado, "Bia", "1234")
    regras.adicionar_livro(estado, "bia", livro(titulo="Primeiro"))
    regras.adicionar_livro(estado, "bia", livro(titulo="Segundo"))

    regras.remover_livro(estado, "bia", 0)

    assert [l["titulo"] for l in estado["participantes"]["bia"]["livros"]] == ["Segundo"]


@pytest.mark.parametrize("indice", [-1, 1, 99])
def test_remover_livro_com_posicao_invalida(estado, indice):
    regras.cadastrar(estado, "Bia", "1234")
    regras.adicionar_livro(estado, "bia", livro())

    with pytest.raises(ErroDeRegra):
        regras.remover_livro(estado, "bia", indice)

    assert len(estado["participantes"]["bia"]["livros"]) == 1


def test_pedido_preenchido(estado):
    regras.cadastrar(estado, "Bia", "1234")
    bia = estado["participantes"]["bia"]
    assert regras.pedido_preenchido(bia) is False

    regras.salvar_pedido(estado, "bia", [], "qualquer coisa de poesia")
    assert regras.pedido_preenchido(bia) is True


# --- sorteio ----------------------------------------------------------------

@pytest.mark.parametrize("n", range(3, 13))
def test_sortear_e_uma_roda_unica(n):
    pessoas = [f"p{i}" for i in range(n)]
    for semente in range(50):
        pares = regras.sortear(pessoas, random.Random(semente))

        assert sorted(pares) == sorted(pessoas)  # todo mundo dá
        assert sorted(pares.values()) == sorted(pessoas)  # todo mundo recebe
        assert all(quem != tirou for quem, tirou in pares.items())
        visitadas, atual = set(), pessoas[0]
        while atual not in visitadas:
            visitadas.add(atual)
            atual = pares[atual]
        assert len(visitadas) == n  # um ciclo só, sem duplas fechadas


def test_sortear_muda_de_uma_vez_para_outra():
    pessoas = ["ana", "bia", "carol", "duda", "eva"]

    resultados = {tuple(sorted(regras.sortear(pessoas, random.Random(s)).items())) for s in range(30)}

    assert len(resultados) > 1


@pytest.mark.parametrize("pessoas", [[], ["ana"], ["ana", "bia"]])
def test_sortear_com_menos_de_tres(pessoas):
    with pytest.raises(ErroDeRegra):
        regras.sortear(pessoas)


def test_embaralhar_vai_e_volta_e_esconde_os_nomes():
    pares = {"mariana": "fernanda", "fernanda": "gabriela", "gabriela": "mariana"}

    texto = regras.embaralhar(pares)

    assert regras.desembaralhar(texto) == pares
    for nome in pares:
        assert nome not in texto


def test_fazer_sorteio_guarda_os_pares_embaralhados():
    estado = grupo("Mariana", "Fernanda", "Gabriela", "Isadora")
    assert regras.sorteio_feito(estado) is False
    assert regras.quem_tirei(estado, "mariana") is None

    regras.fazer_sorteio(estado)

    assert regras.sorteio_feito(estado) is True
    assert isinstance(estado["sorteio"], str)
    for nome in ("mariana", "fernanda", "gabriela", "isadora"):
        assert nome not in estado["sorteio"]
        assert regras.quem_tirei(estado, nome) in estado["participantes"]
        assert regras.quem_tirei(estado, nome) != nome
    tiradas = {regras.quem_tirei(estado, nome) for nome in estado["participantes"]}
    assert tiradas == set(estado["participantes"])


def test_fazer_sorteio_com_duas_pessoas_nao_acontece():
    estado = grupo("Ana", "Bia")

    with pytest.raises(ErroDeRegra):
        regras.fazer_sorteio(estado)

    assert regras.sorteio_feito(estado) is False


def test_sorteio_fecha_cadastro_e_remocao():
    estado = grupo("Ana", "Bia", "Carol")
    regras.fazer_sorteio(estado)

    with pytest.raises(ErroDeRegra):
        regras.cadastrar(estado, "Duda", "1234")
    with pytest.raises(ErroDeRegra):
        regras.remover_participante(estado, "ana")

    assert sorted(estado["participantes"]) == ["ana", "bia", "carol"]


def test_sortear_duas_vezes_mantem_o_primeiro_resultado():
    estado = grupo("Ana", "Bia", "Carol", "Duda")
    regras.fazer_sorteio(estado)
    antes = estado["sorteio"]

    with pytest.raises(ErroDeRegra):
        regras.fazer_sorteio(estado)

    assert estado["sorteio"] == antes


def test_desfazer_sorteio_reabre_o_cadastro():
    estado = grupo("Ana", "Bia", "Carol")
    regras.fazer_sorteio(estado)

    regras.desfazer_sorteio(estado)

    assert regras.sorteio_feito(estado) is False
    assert regras.quem_tirei(estado, "ana") is None
    regras.cadastrar(estado, "Duda", "1234")
    assert "duda" in estado["participantes"]


def test_pedido_continua_editavel_depois_do_sorteio():
    estado = grupo("Ana", "Bia", "Carol")
    regras.fazer_sorteio(estado)

    regras.salvar_pedido(estado, "ana", ["Poesia"], "mudei de ideia")
    regras.adicionar_livro(estado, "ana", livro())

    ana = estado["participantes"]["ana"]
    assert ana["generos"] == ["Poesia"]
    assert ana["recado"] == "mudei de ideia"
    assert len(ana["livros"]) == 1


# --- limite de tentativas ---------------------------------------------------

def test_tentativas_bloqueia_depois_de_cinco_erros():
    agora = [1000.0]
    tentativas = regras.Tentativas(relogio=lambda: agora[0])

    for _ in range(4):
        tentativas.errou("bia")
    assert tentativas.bloqueado("bia") == 0

    tentativas.errou("bia")
    assert tentativas.bloqueado("bia") == pytest.approx(60)
    assert tentativas.bloqueado("duda") == 0  # a trava é por nome

    agora[0] += 61
    assert tentativas.bloqueado("bia") == 0
    tentativas.errou("bia")
    assert tentativas.bloqueado("bia") == 0  # a contagem recomeça do zero


def test_tentativas_acerto_zera_a_contagem():
    tentativas = regras.Tentativas(relogio=lambda: 0.0)
    for _ in range(4):
        tentativas.errou("bia")

    tentativas.acertou("bia")
    tentativas.errou("bia")

    assert tentativas.bloqueado("bia") == 0


# --- gêneros em grupos ------------------------------------------------------

GENEROS_DA_PRIMEIRA_VERSAO = [
    "Romance", "Romance de época", "Fantasia", "Ficção científica", "Distopia", "Suspense e thriller",
    "Mistério e policial", "Terror", "Clássicos", "Literatura brasileira", "Jovem adulto", "Ficção histórica",
    "Poesia", "Contos e crônicas", "Biografia e memórias", "História", "Filosofia", "Autoajuda",
    "HQ e graphic novel", "Mangá", "Infantojuvenil", "Não ficção",
]


def test_generos_ja_escolhidos_na_primeira_versao_continuam_validos(estado):
    regras.cadastrar(estado, "Bia", "1234")

    regras.salvar_pedido(estado, "bia", GENEROS_DA_PRIMEIRA_VERSAO, "")

    assert sorted(estado["participantes"]["bia"]["generos"]) == sorted(GENEROS_DA_PRIMEIRA_VERSAO)


def test_cada_genero_esta_em_um_grupo_so():
    de_todos_os_grupos = [genero for generos in regras.GRUPOS.values() for genero in generos]

    assert len(de_todos_os_grupos) == len(set(de_todos_os_grupos))
    assert list(regras.GENEROS) == de_todos_os_grupos


def test_procurar_genero_ignora_acento_e_caixa():
    assert regras.procurar_generos("ficcao cient") == ["Ficção científica"]
    assert regras.procurar_generos("MANGA") == ["Mangá"]
    assert "Dark romance" in regras.procurar_generos("romance")
    assert regras.procurar_generos("xyzzy") == []
    assert regras.procurar_generos("  ") == []


# --- sessão lembrada pelo navegador -----------------------------------------

def test_sessao_aberta_reconhece_a_pessoa_pelo_token(estado):
    regras.cadastrar(estado, "Bia", "1234")
    regras.cadastrar(estado, "Duda", "1234")

    token = regras.abrir_sessao(estado, "bia")

    assert regras.quem_e(estado, token) == "bia"
    assert token not in str(estado)  # o que fica gravado é só o resumo do token


@pytest.mark.parametrize("token", ["", None, "chute", 123])
def test_token_desconhecido_nao_e_ninguem(estado, token):
    regras.cadastrar(estado, "Bia", "1234")
    regras.abrir_sessao(estado, "bia")

    assert regras.quem_e(estado, token) is None


def test_fechar_sessao_so_derruba_aquele_aparelho(estado):
    regras.cadastrar(estado, "Bia", "1234")
    celular = regras.abrir_sessao(estado, "bia")
    computador = regras.abrir_sessao(estado, "bia")

    regras.fechar_sessao(estado, "bia", celular)

    assert regras.quem_e(estado, celular) is None
    assert regras.quem_e(estado, computador) == "bia"


def test_sexta_sessao_derruba_a_mais_antiga(estado):
    regras.cadastrar(estado, "Bia", "1234")
    tokens = [regras.abrir_sessao(estado, "bia") for _ in range(6)]

    assert regras.quem_e(estado, tokens[0]) is None
    assert [regras.quem_e(estado, t) for t in tokens[1:]] == ["bia"] * 5


def test_zerar_o_pin_derruba_as_sessoes(estado):
    regras.cadastrar(estado, "Bia", "1234")
    token = regras.abrir_sessao(estado, "bia")

    regras.redefinir_pin(estado, "bia")

    assert regras.quem_e(estado, token) is None


def test_cadastro_antigo_sem_sessoes_continua_funcionando(estado):
    regras.cadastrar(estado, "Bia", "1234")
    del estado["participantes"]["bia"]["sessoes"]  # como os dados gravados antes desta versão

    assert regras.quem_e(estado, "qualquer") is None
    token = regras.abrir_sessao(estado, "bia")
    assert regras.quem_e(estado, token) == "bia"
    regras.redefinir_pin(estado, "bia")
    assert regras.quem_e(estado, token) is None


GENEROS_DA_SEGUNDA_VERSAO = [
    "Romance", "Romance contemporâneo", "Romance de época", "Comédia romântica", "Dark romance", "Romantasia",
    "Fantasia", "Alta fantasia", "Fantasia urbana", "Fantasia sombria", "Ficção científica", "Distopia",
    "Cyberpunk", "Pós-apocalíptico", "Viagem no tempo", "Suspense e thriller", "Suspense psicológico",
    "Mistério e policial", "Mistério aconchegante", "True crime", "Terror", "Terror gótico", "Sobrenatural",
    "Clássicos", "Clássicos brasileiros", "Literatura brasileira", "Literatura latino-americana",
    "Literatura africana e afro-brasileira", "Literatura japonesa e coreana", "Ficção literária",
    "Ficção histórica", "Realismo mágico", "Drama familiar", "Jovem adulto", "New adult", "Infantojuvenil",
    "Ficção de conforto", "Humor", "Poesia", "Contos e crônicas", "Teatro", "HQ e graphic novel", "Mangá",
    "Manhwa e webtoon", "Não ficção", "Biografia e memórias", "História", "Filosofia", "Psicologia",
    "Ciência e divulgação", "Autoajuda", "Negócios e finanças", "Ensaios", "Feminismo e sociedade", "Viagem",
    "Gastronomia", "Espiritualidade", "Arte e design",
]


def test_generos_ja_escolhidos_na_segunda_versao_continuam_validos(estado):
    regras.cadastrar(estado, "Bia", "1234")

    regras.salvar_pedido(estado, "bia", GENEROS_DA_SEGUNDA_VERSAO, "")

    assert sorted(estado["participantes"]["bia"]["generos"]) == sorted(GENEROS_DA_SEGUNDA_VERSAO)


@pytest.mark.parametrize("busca, genero, grupo", [
    ("lgbt", "Romance LGBTQIA+", "Romance"),
    ("mitologia", "Mitologia e releituras", "Fantasia e ficção científica"),
    ("academia", "Dark academia", "Suspense, mistério e terror"),
    ("indigena", "Literatura indígena", "Literatura e clássicos"),
    ("fabula", "Fábulas e contos de fadas", "Leves e jovens"),
    ("cordel", "Cordel", "Poesia, contos e teatro"),
    ("tirinha", "Tirinhas", "Quadrinhos"),
    ("reportagem", "Jornalismo e reportagem", "Vida real"),
])
def test_generos_da_terceira_leva_aparecem_na_procura_e_no_grupo_certo(busca, genero, grupo):
    assert genero in regras.procurar_generos(busca)
    assert genero in regras.GRUPOS[grupo]
