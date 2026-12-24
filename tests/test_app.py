"""As telas, dirigidas pelo AppTest do Streamlit: o app roda de verdade, sem navegador."""
import base64
import json
from pathlib import Path

import pytest
import requests
import streamlit as st
from streamlit.testing.v1 import AppTest

import dados
import livros
import navegador
import quiz
import regras

APP = str(Path(__file__).resolve().parent.parent / "app.py")
ARQUIVO = "amigolivro_dados.json"
SENHA = "senha-de-teste"

TORTO_ARADO = {
    "titulo": "Torto Arado",
    "autor": "Itamar Vieira Junior",
    "ano": 2019,
    "capa": "https://covers.openlibrary.org/b/id/1-M.jpg",
    "link": "https://openlibrary.org/works/OL1W",
    "fonte": "openlibrary",
}


@pytest.fixture(autouse=True)
def ambiente_limpo(tmp_path, monkeypatch):
    """Cada teste roda numa pasta vazia, sem cache de outro teste e sem rede."""
    monkeypatch.chdir(tmp_path)
    st.cache_resource.clear()
    st.cache_data.clear()

    def sem_rede(*args, **kwargs):
        raise AssertionError("o teste tentou usar a rede")

    monkeypatch.setattr(requests, "get", sem_rede)
    monkeypatch.setattr(requests, "patch", sem_rede)
    yield
    st.cache_resource.clear()
    st.cache_data.clear()


def semear(*nomes, preparar=None, pares=None):
    """Grava o arquivo de dados antes de o app subir."""
    estado = regras.estado_inicial()
    for nome in nomes:
        regras.cadastrar(estado, nome, "1234")
    if preparar:
        preparar(estado)
    if pares:
        estado["sorteio"] = regras.embaralhar(pares)
    Path(ARQUIVO).write_text(json.dumps(estado), encoding="utf-8")


def gravado():
    return json.loads(Path(ARQUIVO).read_text(encoding="utf-8"))


def abrir(senha_admin=SENHA, endereco=None, **segredos):
    at = AppTest.from_file(APP, default_timeout=30)
    if senha_admin:
        at.secrets["SENHA_ADMIN"] = senha_admin
    for nome, valor in segredos.items():
        at.secrets[nome] = valor
    for nome, valor in (endereco or {}).items():  # o que vem depois do "?" no endereço da página
        at.query_params[nome] = valor
    at.run()
    assert not at.exception, at.exception
    return at


def entrar(at, nome, pin="1234"):
    at.selectbox(key="entrar_quem").select(nome).run()
    at.text_input(key="entrar_pin").input(pin)
    at.button(key="btn_entrar").click().run()
    assert not at.exception, at.exception
    return at


def abrir_area_do_organizador(at, senha=SENHA):
    at.text_input(key="adm_senha").input(senha)
    at.button(key="btn_adm").click().run()
    assert not at.exception, at.exception
    return at


def tem(lista, chave):
    return any(elemento.key == chave for elemento in lista)


def esta_dentro(at):
    """Dentro do app a pessoa vê as abas; na entrada, não."""
    return tem(at.segmented_control, "aba")


def navegador_que_lembra(monkeypatch, token=None, rascunho=None):
    """Troca a memória do navegador por uma de mentira e devolve a lista do que o app pediu a ela."""
    pedidos = []

    def memoria(**pedido):
        pedidos.append(pedido)
        return token, rascunho

    monkeypatch.setattr(navegador, "memoria", memoria)
    return pedidos


def ficha(at):
    achadas = [h.value for h in at.html if 'class="ficha"' in h.value]
    return achadas[0] if achadas else None


def textos(at):
    partes = []
    for lista in (at.title, at.header, at.subheader, at.markdown, at.caption, at.html, at.text,
                  at.info, at.success, at.warning, at.error):
        partes += [str(elemento.value) for elemento in lista]
    return "\n".join(partes)


# --- entrada ----------------------------------------------------------------

def test_cadastro_entra_e_mostra_meu_pedido():
    at = abrir()
    assert not esta_dentro(at)

    at.text_input(key="novo_nome").input("Bia")
    at.text_input(key="novo_pin").input("1234")
    at.button(key="btn_cadastrar").click().run()

    assert not at.exception
    assert gravado()["participantes"]["bia"]["nome"] == "Bia"
    assert esta_dentro(at)


def test_cadastro_com_pin_invalido_mostra_erro_e_nao_grava():
    at = abrir()

    at.text_input(key="novo_nome").input("Bia")
    at.text_input(key="novo_pin").input("12")
    at.button(key="btn_cadastrar").click().run()

    assert at.error
    assert not esta_dentro(at)
    assert not Path(ARQUIVO).exists()


def test_pin_errado_nao_entra_e_certo_entra():
    semear("Bia", "Duda", "Eva")

    at = entrar(abrir(), "Bia", pin="9999")
    assert at.error
    assert not esta_dentro(at)

    at.text_input(key="entrar_pin").input("1234")
    at.button(key="btn_entrar").click().run()
    assert esta_dentro(at)


def test_cinco_pins_errados_travam_ate_o_pin_certo():
    semear("Bia", "Duda", "Eva")
    at = abrir()
    at.selectbox(key="entrar_quem").select("Bia").run()
    for _ in range(5):
        at.text_input(key="entrar_pin").input("0000")
        at.button(key="btn_entrar").click().run()
        assert at.error  # toda tentativa errada explica o que houve, inclusive a que trava

    at.text_input(key="entrar_pin").input("1234")
    at.button(key="btn_entrar").click().run()

    assert at.error
    assert not esta_dentro(at)


def test_pin_redefinido_pede_um_novo():
    semear("Bia", "Duda", "Eva", preparar=lambda estado: regras.redefinir_pin(estado, "bia"))
    at = abrir()

    at.selectbox(key="entrar_quem").select("Bia").run()
    at.text_input(key="pin_novo").input("5678")
    at.button(key="btn_definir_pin").click().run()

    assert not at.exception
    assert esta_dentro(at)
    assert regras.conferir_pin(gravado(), "bia", "5678")


def test_sair_volta_para_a_entrada():
    semear("Bia", "Duda", "Eva")
    at = entrar(abrir(), "Bia")

    at.button(key="btn_sair").click().run()

    assert not esta_dentro(at)
    assert tem(at.selectbox, "entrar_quem")


def test_cadastro_fecha_depois_do_sorteio():
    semear("Bia", "Duda", "Eva", pares={"bia": "duda", "duda": "eva", "eva": "bia"})

    at = abrir()

    assert tem(at.selectbox, "entrar_quem")
    assert not tem(at.text_input, "novo_nome")


# --- meu pedido -------------------------------------------------------------

def test_salvar_pedido_grava_generos_e_recado():
    semear("Bia", "Duda", "Eva")
    at = entrar(abrir(), "Bia")

    at.text_input(key="genero_busca").input("ficcao cient").run()  # sem acento, como no teclado do celular
    at.pills(key="genero_achados").set_value(["Ficção científica"]).run()
    at.text_input(key="genero_busca").input("terror").run()
    at.pills(key="genero_achados").set_value(["Terror", "Terror gótico"]).run()
    at.text_area(key="pedido_recado").input("já tenho Duna").run()

    assert not at.exception
    bia = gravado()["participantes"]["bia"]
    assert bia["generos"] == ["Ficção científica", "Terror", "Terror gótico"]
    assert bia["recado"] == "já tenho Duna"


def test_tocar_num_genero_escolhido_tira_ele_do_pedido():
    def pedido_da_bia(estado):
        regras.salvar_pedido(estado, "bia", ["Poesia", "Terror", "Mangá"], "")

    semear("Bia", "Duda", "Eva", preparar=pedido_da_bia)
    at = entrar(abrir(), "Bia")

    at.pills(key="pedido_generos").set_value(["Terror", "Mangá"]).run()

    assert not at.exception
    assert gravado()["participantes"]["bia"]["generos"] == ["Terror", "Mangá"]


def test_procura_sem_resultado_avisa_e_nao_quebra():
    semear("Bia", "Duda", "Eva")
    at = entrar(abrir(), "Bia")

    at.text_input(key="genero_busca").input("culinária marciana").run()

    assert not at.exception
    assert not tem(at.pills, "genero_achados")
    assert any("Não achei um gênero" in legenda.value for legenda in at.caption)


def test_genero_marcado_num_grupo_se_soma_aos_outros():
    def pedido_da_bia(estado):
        regras.salvar_pedido(estado, "bia", ["Poesia", "Terror"], "recado antigo")

    semear("Bia", "Duda", "Eva", preparar=pedido_da_bia)
    at = entrar(abrir(), "Bia")
    grupo = list(regras.GRUPOS).index("Suspense, mistério e terror")
    assert at.pills(key=f"grupo_{grupo}").value == ["Terror"]

    at.pills(key=f"grupo_{grupo}").set_value(["True crime", "Terror gótico"]).run()

    assert not at.exception
    bia = gravado()["participantes"]["bia"]
    assert sorted(bia["generos"]) == ["Poesia", "Terror gótico", "True crime"]
    assert bia["recado"] == "recado antigo"
    assert sorted(at.pills(key="pedido_generos").value) == ["Poesia", "Terror gótico", "True crime"]


def test_falha_ao_gravar_genero_nao_deixa_a_tela_mentir(monkeypatch):
    semear("Bia", "Duda", "Eva")
    at = entrar(abrir(), "Bia")

    def disco_cheio(self, texto):
        raise dados.ErroDeDados("Não consegui gravar agora.")

    monkeypatch.setattr(dados.Arquivo, "salvar", disco_cheio)
    at.pills(key="grupo_1").set_value(["Fantasia"]).run()

    assert not at.exception
    assert [e.value for e in at.error] == ["Não consegui gravar agora."]
    assert at.pills(key="grupo_1").value == []  # a tela volta a mostrar o que está gravado de verdade
    assert not tem(at.pills, "pedido_generos")


def test_pedido_salvo_volta_preenchido_na_proxima_visita():
    def pedido_da_bia(estado):
        regras.salvar_pedido(estado, "bia", ["Poesia"], "nada de capa dura")

    semear("Bia", "Duda", "Eva", preparar=pedido_da_bia)

    at = entrar(abrir(), "Bia")

    assert at.pills(key="pedido_generos").value == ["Poesia"]
    assert at.text_area(key="pedido_recado").value == "nada de capa dura"


def test_livro_a_mao_entra_na_lista():
    semear("Bia", "Duda", "Eva")
    at = entrar(abrir(), "Bia")

    at.text_input(key="manual_titulo").input("Capitães da Areia")
    at.text_input(key="manual_autor").input("Jorge Amado")
    at.button(key="btn_manual").click().run()

    assert not at.exception
    assert gravado()["participantes"]["bia"]["livros"] == [
        {"titulo": "Capitães da Areia", "autor": "Jorge Amado", "ano": None, "capa": None, "link": None,
         "fonte": "manual"}
    ]
    assert "Capitães da Areia" in textos(at)


def test_busca_mostra_resultados_e_adiciona(monkeypatch):
    pedidos = []

    def buscar(consulta, chave_google=None):
        pedidos.append((consulta, chave_google))
        return [TORTO_ARADO]

    monkeypatch.setattr(livros, "buscar", buscar)
    semear("Bia", "Duda", "Eva")
    at = entrar(abrir(), "Bia")

    at.text_input(key="busca_texto").input("torto arado")
    at.button(key="btn_buscar").click().run()
    assert "Torto Arado" in textos(at)
    at.button(key="add_0").click().run()

    assert not at.exception
    assert pedidos == [("torto arado", None)]
    assert gravado()["participantes"]["bia"]["livros"] == [TORTO_ARADO]


def test_busca_usa_a_chave_do_google_quando_configurada(monkeypatch):
    pedidos = []

    def buscar(consulta, chave_google=None):
        pedidos.append((consulta, chave_google))
        return []

    monkeypatch.setattr(livros, "buscar", buscar)
    semear("Bia", "Duda", "Eva")
    at = entrar(abrir(GOOGLE_BOOKS_KEY="chave-do-google"), "Bia")

    at.text_input(key="busca_texto").input("duna")
    at.button(key="btn_buscar").click().run()

    assert pedidos == [("duna", "chave-do-google")]


def test_busca_sem_resultado_avisa_e_nao_quebra(monkeypatch):
    monkeypatch.setattr(livros, "buscar", lambda consulta, chave_google=None: [])
    semear("Bia", "Duda", "Eva")
    at = entrar(abrir(), "Bia")

    at.text_input(key="busca_texto").input("xyzzy")
    at.button(key="btn_buscar").click().run()

    assert not at.exception
    assert at.info or at.warning
    assert not tem(at.button, "add_0")


def test_busca_fora_do_ar_mostra_o_erro_e_o_resto_continua(monkeypatch):
    def fora_do_ar(consulta, chave_google=None):
        raise livros.ErroDeBusca("A busca de livros não respondeu agora.")

    monkeypatch.setattr(livros, "buscar", fora_do_ar)
    semear("Bia", "Duda", "Eva")
    at = entrar(abrir(), "Bia")

    at.text_input(key="busca_texto").input("duna")
    at.button(key="btn_buscar").click().run()

    assert not at.exception
    assert [e.value for e in at.error] == ["A busca de livros não respondeu agora."]
    assert tem(at.text_input, "manual_titulo")  # dá para digitar à mão


def test_tirar_livro_da_lista():
    def com_livro(estado):
        regras.adicionar_livro(estado, "bia", TORTO_ARADO)

    semear("Bia", "Duda", "Eva", preparar=com_livro)
    at = entrar(abrir(), "Bia")

    at.button(key="rem_0").click().run()

    assert not at.exception
    assert gravado()["participantes"]["bia"]["livros"] == []


# --- organizador ------------------------------------------------------------

def test_sem_senha_admin_a_area_fica_trancada():
    semear("Bia", "Duda", "Eva")

    at = abrir(senha_admin=None)

    assert not tem(at.text_input, "adm_senha")
    assert not tem(at.button, "btn_sortear")
    assert "SENHA_ADMIN" in textos(at)


def test_senha_admin_errada_nao_abre():
    semear("Bia", "Duda", "Eva")

    at = abrir_area_do_organizador(abrir(), senha="chute")

    assert at.error
    assert not tem(at.button, "btn_sortear")


def test_sorteio_exige_tres_pessoas():
    semear("Bia", "Duda")

    at = abrir_area_do_organizador(abrir())

    assert not tem(at.button, "btn_sortear")
    assert gravado()["sorteio"] is None


def test_sortear_sem_confirmar_nao_sorteia():
    semear("Bia", "Duda", "Eva")
    at = abrir_area_do_organizador(abrir())

    at.button(key="btn_sortear").click().run()

    assert not at.exception
    assert gravado()["sorteio"] is None


def test_sorteio_e_revelacao():
    def pedidos(estado):
        for quem in ("bia", "duda", "eva"):
            regras.salvar_pedido(estado, quem, ["Fantasia"], f"recado da {quem}")

    semear("Bia", "Duda", "Eva", preparar=pedidos)
    at = abrir_area_do_organizador(abrir())
    at.checkbox(key="adm_confirma").check()
    at.button(key="btn_sortear").click().run()
    assert not at.exception

    pares = json.loads(base64.b64decode(gravado()["sorteio"]))
    nomes = {"bia": "Bia", "duda": "Duda", "eva": "Eva"}
    assert sorted(pares) == sorted(pares.values()) == ["bia", "duda", "eva"]

    for quem, tirou in pares.items():
        (outra,) = set(nomes) - {quem, tirou}
        pessoa = entrar(abrir(), nomes[quem])
        assert ficha(pessoa) is None  # o nome só aparece depois do botão
        pessoa.button(key="btn_revelar").click().run()

        assert not pessoa.exception
        assert f">{nomes[tirou]}<" in ficha(pessoa)
        assert f"recado da {tirou}" in ficha(pessoa)
        assert f"recado da {outra}" not in ficha(pessoa)
        assert f">{nomes[outra]}<" not in ficha(pessoa)


def test_antes_do_sorteio_quem_eu_tirei_so_avisa():
    semear("Bia", "Duda", "Eva")

    at = entrar(abrir(endereco={"aba": "tirei"}), "Bia")

    assert "O sorteio ainda não aconteceu" in textos(at)
    assert not tem(at.button, "btn_revelar")
    assert ficha(at) is None


def test_organizador_ve_a_mesma_tela_qualquer_que_seja_o_sorteio():
    telas = []
    for pares in (
        {"bia": "duda", "duda": "eva", "eva": "bia"},
        {"bia": "eva", "eva": "duda", "duda": "bia"},
    ):
        st.cache_resource.clear()
        semear("Bia", "Duda", "Eva", pares=pares)
        at = abrir_area_do_organizador(abrir())
        assert tem(at.button, "btn_desfazer")  # a área abriu e o sorteio está feito
        telas.append(textos(at))
        assert gravado()["sorteio"] not in textos(at)

    assert telas[0] == telas[1]


def test_revelacao_escapa_html():
    def pedido_com_marcacao(estado):
        regras.salvar_pedido(estado, "<i>duda</i>", [], '<b>oi</b> <script>alert("x")</script>')
        regras.adicionar_livro(
            estado, "<i>duda</i>", {"titulo": "<img src=x onerror=alert(1)>", "autor": "A & B"}
        )

    semear("Bia", "<i>Duda</i>", "Eva", preparar=pedido_com_marcacao,
           pares={"bia": "<i>duda</i>", "<i>duda</i>": "eva", "eva": "bia"})
    at = entrar(abrir(), "Bia")

    at.button(key="btn_revelar").click().run()

    html = ficha(at)
    assert "&lt;i&gt;Duda&lt;/i&gt;" in html
    assert "&lt;b&gt;oi&lt;/b&gt;" in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html
    assert "A &amp; B" in html
    for cru in ("<i>Duda", "<b>oi", "<script", "<img src=x"):
        assert cru not in html


def test_ideias_por_genero_na_revelacao(monkeypatch):
    pedidos = []

    def ideias(genero, chave_google=None):
        pedidos.append(genero)
        return [TORTO_ARADO]

    monkeypatch.setattr(livros, "ideias", ideias)

    def pedido_da_duda(estado):
        regras.salvar_pedido(estado, "duda", ["Literatura brasileira"], "")

    semear("Bia", "Duda", "Eva", preparar=pedido_da_duda,
           pares={"bia": "duda", "duda": "eva", "eva": "bia"})
    at = entrar(abrir(), "Bia")
    at.button(key="btn_revelar").click().run()

    at.pills(key="ideias_genero").set_value("Literatura brasileira").run()

    assert not at.exception
    assert pedidos == ["Literatura brasileira"]
    assert "Torto Arado" in textos(at)


def test_organizador_redefine_pin():
    semear("Bia", "Duda", "Eva")
    at = abrir_area_do_organizador(abrir())

    at.selectbox(key="adm_quem").select("Duda").run()
    at.button(key="btn_adm_pin").click().run()

    assert not at.exception
    participantes = gravado()["participantes"]
    assert participantes["duda"]["pin"] is None
    assert participantes["bia"]["pin"] is not None


def test_organizador_remove_so_com_confirmacao():
    semear("Bia", "Duda", "Eva")
    at = abrir_area_do_organizador(abrir())
    at.selectbox(key="adm_quem").select("Duda").run()

    at.button(key="btn_adm_remover").click().run()
    assert sorted(gravado()["participantes"]) == ["bia", "duda", "eva"]

    at.checkbox(key="adm_confirma_remover").check()
    at.button(key="btn_adm_remover").click().run()
    assert not at.exception
    assert sorted(gravado()["participantes"]) == ["bia", "eva"]


def test_organizador_desfaz_o_sorteio_so_com_confirmacao():
    semear("Bia", "Duda", "Eva", pares={"bia": "duda", "duda": "eva", "eva": "bia"})
    at = abrir_area_do_organizador(abrir())

    at.button(key="btn_desfazer").click().run()
    assert gravado()["sorteio"] is not None

    at.checkbox(key="adm_confirma_desfazer").check()
    at.button(key="btn_desfazer").click().run()
    assert not at.exception
    assert gravado()["sorteio"] is None


def test_quem_foi_removida_volta_para_a_entrada_sem_erro():
    semear("Bia", "Duda", "Eva")
    da_duda = entrar(abrir(), "Duda")
    do_organizador = abrir_area_do_organizador(abrir())
    do_organizador.selectbox(key="adm_quem").select("Duda").run()
    do_organizador.checkbox(key="adm_confirma_remover").check()
    do_organizador.button(key="btn_adm_remover").click().run()

    da_duda.run()

    assert not da_duda.exception
    assert not esta_dentro(da_duda)


# --- onde os dados moram ----------------------------------------------------

def test_arquivo_local_avisa_que_nao_sobrevive_na_nuvem():
    semear("Bia", "Duda", "Eva")

    at = abrir_area_do_organizador(abrir())

    assert any("GITHUB_TOKEN" in aviso.value for aviso in at.warning)


def test_com_token_e_gist_id_os_dados_vem_do_gist(monkeypatch):
    estado = regras.estado_inicial()
    regras.cadastrar(estado, "Gabi do Gist", "1234")
    pedidos = []

    class Resposta:
        status_code = 200

        def json(self):
            return {"id": "abc123", "files": {"amigolivro.json": {"content": json.dumps(estado)}}}

    def get(url, **kwargs):
        pedidos.append((url, kwargs["headers"]["Authorization"]))
        return Resposta()

    monkeypatch.setattr(requests, "get", get)

    at = abrir(GITHUB_TOKEN="tok", GIST_ID="abc123")

    assert pedidos == [("https://api.github.com/gists/abc123", "Bearer tok")]
    assert at.selectbox(key="entrar_quem").options == ["Gabi do Gist"]
    assert not Path(ARQUIVO).exists()


def test_gist_fora_do_ar_mostra_erro_em_vez_de_tela_quebrada(monkeypatch):
    def get(url, **kwargs):
        raise requests.ConnectionError("sem rede")

    monkeypatch.setattr(requests, "get", get)

    at = AppTest.from_file(APP, default_timeout=30)
    at.secrets["GITHUB_TOKEN"] = "tok"
    at.secrets["GIST_ID"] = "abc123"
    at.run()

    assert not at.exception
    assert at.error
    assert not tem(at.text_input, "novo_nome")  # sem dados carregados, ninguém cadastra por cima


# --- voltar de onde parou ---------------------------------------------------

def test_entrar_manda_o_navegador_guardar_a_sessao(monkeypatch):
    pedidos = navegador_que_lembra(monkeypatch)
    semear("Bia", "Duda", "Eva")

    entrar(abrir(), "Bia")

    guardados = [pedido["guardar"] for pedido in pedidos if pedido["guardar"]]
    assert len(guardados) == 1
    assert regras.quem_e(gravado(), guardados[0]) == "bia"


def test_quem_ja_entrou_neste_navegador_volta_sem_pin(monkeypatch):
    tokens = []
    semear("Bia", "Duda", "Eva", preparar=lambda estado: tokens.append(regras.abrir_sessao(estado, "bia")))
    navegador_que_lembra(monkeypatch, token=tokens[0])

    at = abrir()

    assert esta_dentro(at)
    assert "Olá, Bia." in textos(at)


def test_volta_na_mesma_aba_e_na_mesma_pergunta_do_quiz(monkeypatch):
    tokens = []
    semear("Bia", "Duda", "Eva", preparar=lambda estado: tokens.append(regras.abrir_sessao(estado, "bia")))
    navegador_que_lembra(monkeypatch, token=tokens[0])

    at = abrir(endereco={"aba": "quiz", "quiz": "02"})

    assert at.segmented_control(key="aba").value == "Quiz"
    assert "Pergunta 3 de 10" in [barra.text for barra in at.get("progress")]
    assert tem(at.button, "quiz_2_0")


def test_token_que_nao_vale_mais_cai_na_entrada(monkeypatch):
    semear("Bia", "Duda", "Eva")
    navegador_que_lembra(monkeypatch, token="token-de-uma-sessao-que-foi-zerada")

    at = abrir()

    assert not at.exception
    assert not esta_dentro(at)


def test_sair_fecha_a_sessao_e_manda_o_navegador_esquecer(monkeypatch):
    pedidos = navegador_que_lembra(monkeypatch)
    semear("Bia", "Duda", "Eva")
    at = entrar(abrir(), "Bia")
    token = next(pedido["guardar"] for pedido in pedidos if pedido["guardar"])

    at.button(key="btn_sair").click().run()

    assert regras.quem_e(gravado(), token) is None
    assert any(pedido["esquecer"] for pedido in pedidos)
    assert not esta_dentro(at)


def test_recado_digitado_e_gravado_sem_sair_do_campo(monkeypatch):
    tokens = []
    semear("Bia", "Duda", "Eva", preparar=lambda estado: tokens.append(regras.abrir_sessao(estado, "bia")))
    navegador_que_lembra(monkeypatch, token=tokens[0], rascunho={"quem": "bia", "texto": "ainda estou digitan"})

    at = abrir()

    assert not at.exception
    assert gravado()["participantes"]["bia"]["recado"] == "ainda estou digitan"
    assert at.text_area(key="pedido_recado").value == "ainda estou digitan"


def test_rascunho_de_outra_pessoa_nao_entra_no_meu_recado(monkeypatch):
    tokens = []
    semear("Bia", "Duda", "Eva", preparar=lambda estado: tokens.append(regras.abrir_sessao(estado, "bia")))
    navegador_que_lembra(monkeypatch, token=tokens[0], rascunho={"quem": "duda", "texto": "recado da Duda"})

    abrir()

    participantes = gravado()["participantes"]
    assert participantes["bia"]["recado"] == ""
    assert participantes["duda"]["recado"] == ""


# --- quiz -------------------------------------------------------------------

def test_quiz_do_comeco_ao_fim_e_adota_os_generos(monkeypatch):
    monkeypatch.setattr(livros, "ideias", lambda genero, chave_google=None: [TORTO_ARADO])

    def pedido_da_bia(estado):
        regras.salvar_pedido(estado, "bia", ["Poesia", "Romantasia"], "")

    semear("Bia", "Duda", "Eva", preparar=pedido_da_bia)
    at = entrar(abrir(endereco={"aba": "quiz"}), "Bia")
    assert "Pergunta 1 de 10" in [barra.text for barra in at.get("progress")]

    for numero in range(10):
        at.button(key=f"quiz_{numero}_0").click().run()
    assert not at.exception
    assert at.query_params["quiz"] == "0000000000"
    # marcando sempre a primeira: Raiz brasileira na frente e Curiosidade em pessoa em segundo (ver test_quiz.py)
    assert "Raiz brasileira" in textos(at)
    assert "Curiosidade em pessoa" in textos(at)

    at.button(key="quiz_adotar").click().run()
    assert gravado()["participantes"]["bia"]["generos"] == [
        "Romantasia", "Clássicos brasileiros", "Literatura brasileira", "Poesia", "Contos e crônicas", "Cordel",
        "Biografia e memórias", "História",
    ]
    assert not tem(at.button, "quiz_adotar")  # já está tudo no pedido

    at.pills(key="quiz_ideias").set_value("Literatura brasileira").run()
    at.button(key="qadd_0").click().run()
    assert gravado()["participantes"]["bia"]["livros"] == [TORTO_ARADO]


def test_quiz_indica_livros_do_perfil_sem_depender_da_busca(monkeypatch):
    def busca_fora_do_ar(*args, **kwargs):
        raise AssertionError("os livros do resultado não podem depender da busca")

    monkeypatch.setattr(livros, "ideias", busca_fora_do_ar)
    monkeypatch.setattr(livros, "buscar", busca_fora_do_ar)
    semear("Bia", "Duda", "Eva")

    at = entrar(abrir(endereco={"aba": "quiz", "quiz": "0000000000"}), "Bia")

    assert not at.exception
    for titulo in ("Torto Arado", "Capitães da Areia", "Auto da Compadecida", "Eu Sou Malala"):
        assert titulo in textos(at)
    assert [at.button(key=f"qlivro_{i}").label for i in range(4)] == ["Quero"] * 4


def test_quiz_poe_um_livro_indicado_na_lista_com_um_toque():
    semear("Bia", "Duda", "Eva")
    at = entrar(abrir(endereco={"aba": "quiz", "quiz": "0000000000"}), "Bia")

    at.button(key="qlivro_1").click().run()

    assert not at.exception
    assert gravado()["participantes"]["bia"]["livros"] == [
        {"titulo": "Capitães da Areia", "autor": "Jorge Amado", "ano": None, "capa": None, "link": None, "fonte": "manual"},
    ]
    # quem já tem o livro na lista vê isso no lugar do botão de pedir, e não consegue pedir duas vezes
    assert (at.button(key="qlivro_1").label, at.button(key="qlivro_1").disabled) == ("Na lista", True)
    assert (at.button(key="qlivro_0").label, at.button(key="qlivro_0").disabled) == ("Quero", False)


def test_quiz_reconhece_o_livro_que_ja_estava_na_lista_mesmo_escrito_de_outro_jeito():
    def bia_ja_pediu(estado):
        regras.adicionar_livro(estado, "bia", {"titulo": "torto  arado", "autor": "ITAMAR VIEIRA JUNIOR"})

    semear("Bia", "Duda", "Eva", preparar=bia_ja_pediu)

    at = entrar(abrir(endereco={"aba": "quiz", "quiz": "0000000000"}), "Bia")

    assert (at.button(key="qlivro_0").label, at.button(key="qlivro_0").disabled) == ("Na lista", True)


def test_quiz_volta_uma_pergunta_e_recomeca():
    semear("Bia", "Duda", "Eva")
    at = entrar(abrir(endereco={"aba": "quiz", "quiz": "012"}), "Bia")
    assert tem(at.button, "quiz_3_0")

    at.button(key="quiz_voltar").click().run()
    assert at.query_params["quiz"] == "01"
    assert tem(at.button, "quiz_2_0")


def test_quiz_com_endereco_estranho_recomeca_sem_erro():
    semear("Bia", "Duda", "Eva")

    at = entrar(abrir(endereco={"aba": "quiz", "quiz": "9zz<script>"}), "Bia")

    assert not at.exception
    assert tem(at.button, "quiz_0_0")


def test_aba_sem_marca_volta_para_a_do_endereco_em_vez_de_quebrar(monkeypatch):
    # No navegador, uma execução pedida no meio de outra pode deixar as abas sem nenhuma marcada.
    navegador_que_lembra(monkeypatch)
    semear("Bia", "Duda", "Eva")
    at = entrar(abrir(), "Bia")
    assert at.segmented_control(key="aba").value == "Meu pedido"

    at.segmented_control(key="aba").set_value(None).run()

    assert not at.exception, at.exception
    assert tem(at.text_input, "genero_busca")  # continua em "Meu pedido"


# Quando o navegador monta um campo do zero (uma execução interrompeu a outra), ele usa o valor
# inicial que veio junto com o campo. Se esse valor fosse vazio, o vazio voltava para o servidor
# e era gravado por cima do recado; nas abas, nenhuma ficava marcada.

def test_o_campo_do_recado_ja_nasce_com_o_recado_gravado(monkeypatch):
    navegador_que_lembra(monkeypatch)
    semear("Bia", "Duda", "Eva", preparar=lambda estado: regras.salvar_pedido(estado, "bia", [], "amo capa dura"))

    at = entrar(abrir(), "Bia")

    assert at.text_area(key="pedido_recado").proto.default == "amo capa dura"
    assert at.text_area(key="pedido_recado").value == "amo capa dura"


def test_as_abas_ja_nascem_com_a_do_endereco_marcada(monkeypatch):
    tokens = []
    semear("Bia", "Duda", "Eva", preparar=lambda estado: tokens.append(regras.abrir_sessao(estado, "bia")))
    navegador_que_lembra(monkeypatch, token=tokens[0])

    at = abrir(endereco={"aba": "quiz"})

    assert list(at.segmented_control(key="aba").proto.default) == [1]  # 0 = Meu pedido, 1 = Quiz



def test_o_numero_de_perguntas_que_o_app_anuncia_e_o_do_quiz():
    semear("Bia", "Duda", "Eva")
    anunciado = f"{len(quiz.PERGUNTAS)} perguntas"

    assert anunciado in textos(entrar(abrir(), "Bia"))  # o convite em "Meu pedido"
    assert anunciado in textos(entrar(abrir(endereco={"aba": "quiz"}), "Bia"))  # a abertura do próprio quiz


def test_sugestao_sem_edicao_em_portugues_avisa_que_o_titulo_e_o_original(monkeypatch):
    estacao = {"titulo": "Station Eleven", "autor": "Emily St. John Mandel", "ano": 2014, "capa": None, "link": None,
               "fonte": "openlibrary", "original": True}
    estrada = {"titulo": "A Estrada", "autor": "Cormac McCarthy", "ano": 2006, "capa": None, "link": None,
               "fonte": "openlibrary", "original": False}
    monkeypatch.setattr(livros, "ideias", lambda genero, chave_google=None: [estrada, estacao])
    semear("Bia", "Duda", "Eva")
    at = entrar(abrir(endereco={"aba": "quiz", "quiz": "0000000000"}), "Bia")

    at.pills(key="quiz_ideias").set_value("Poesia").run()

    assert "Emily St. John Mandel, 2014 (título\u00a0original)" in textos(at)  # \u00a0: espaço que não quebra a linha
    assert "Cormac McCarthy, 2006<" in textos(at)  # o que tem edição em português não leva o aviso

    at.button(key="qadd_1").click().run()  # pedir o livro guarda só os dados do livro, sem o aviso
    assert gravado()["participantes"]["bia"]["livros"] == [
        {"titulo": "Station Eleven", "autor": "Emily St. John Mandel", "ano": 2014, "capa": None, "link": None,
         "fonte": "openlibrary"},
    ]
