"""Amigolivro: amigo secreto de livros.

Este arquivo só desenha telas. As regras estão em regras.py, a gravação em
dados.py e a busca de livros em livros.py.

Texto digitado por participante (nome, recado, título, autor) nunca passa por
st.write/st.markdown, que interpretam Markdown: ele entra em HTML próprio,
sempre escapado.
"""
import hmac
import math
from html import escape
from pathlib import Path

import streamlit as st

import dados
import livros
import regras

AQUI = Path(__file__).parent
ARQUIVO_LOCAL = "amigolivro_dados.json"


# --- configuração e recursos compartilhados ---------------------------------

def segredo(nome):
    try:
        return st.secrets.get(nome) or None
    except FileNotFoundError:  # não existe secrets.toml nenhum
        return None


@st.cache_resource
def banco():
    token, gist_id = segredo("GITHUB_TOKEN"), segredo("GIST_ID")
    if token and gist_id:
        return dados.Dados(dados.Gist(token, gist_id))
    return dados.Dados(dados.Arquivo(ARQUIVO_LOCAL))


@st.cache_resource
def tentativas():
    return regras.Tentativas()


@st.cache_data(ttl=900, show_spinner=False)
def buscar_livros(consulta):
    return livros.buscar(consulta, chave_google=segredo("GOOGLE_BOOKS_KEY"))


@st.cache_data(ttl=900, show_spinner=False)
def ideias_de(genero):
    return livros.ideias(genero, chave_google=segredo("GOOGLE_BOOKS_KEY"))


def gravar(mudanca, aviso=None):
    """Aplica a mudança no estado. Se não der, mostra o motivo e devolve False."""
    try:
        banco().alterar(mudanca)
    except (regras.ErroDeRegra, dados.ErroDeDados) as erro:
        st.error(str(erro))
        return False
    if aviso:
        st.session_state["aviso"] = aviso  # aparece depois do st.rerun()
    return True


def conferir_com_limite(quem, confere, errado):
    """Roda `confere()` respeitando a trava de tentativas. Se não passar, mostra o motivo."""
    if not tentativas().bloqueado(quem):
        if confere():
            tentativas().acertou(quem)
            return True
        tentativas().errou(quem)
    espera = tentativas().bloqueado(quem)  # o erro de agora pode ter sido o que travou
    if espera:
        st.error(f"Muitas tentativas erradas. Espere {math.ceil(espera)} segundos e tente de novo.")
    else:
        st.error(errado)
    return False


def nomes_em_ordem(participantes):
    return sorted((p["nome"] for p in participantes.values()), key=regras.chave)


# --- pedaços de HTML (tudo que vem de participante é escapado) --------------

def html_do_livro(livro):
    if livro.get("capa"):
        capa = f'<img class="capa" src="{escape(livro["capa"])}" alt="" loading="lazy">'
    else:
        capa = '<span class="capa sem-capa" aria-hidden="true"></span>'
    titulo = escape(livro["titulo"])
    if livro.get("link"):
        titulo = f'<a href="{escape(livro["link"])}" target="_blank" rel="noopener noreferrer">{titulo}</a>'
    detalhe = ", ".join(parte for parte in (livro.get("autor"), str(livro.get("ano") or "")) if parte)
    return (
        f'<div class="livro">{capa}<p><span class="livro-titulo">{titulo}</span>'
        f'<span class="livro-detalhe">{escape(detalhe)}</span></p></div>'
    )


def html_da_ficha(pessoa):
    linhas = [("você tirou", f'<span class="carimbo">{escape(pessoa["nome"])}</span>')]
    if pessoa["generos"]:
        linhas.append(("gêneros", escape(", ".join(pessoa["generos"]))))
    if pessoa["livros"]:
        linhas.append(("quer ganhar", "".join(html_do_livro(livro) for livro in pessoa["livros"])))
    if pessoa["recado"]:
        linhas.append(("recado", f'<span class="recado">{escape(pessoa["recado"])}</span>'))
    if not regras.pedido_preenchido(pessoa):
        linhas.append(("pedido", "Ainda em branco. Vale lembrar o grupo de preencher, sem entregar quem você tirou."))
    corpo = "".join(f'<div class="linha"><dt>{rotulo}</dt><dd>{valor}</dd></div>' for rotulo, valor in linhas)
    return f'<section class="ficha"><p class="ficha-titulo">Ficha de empréstimo</p><dl>{corpo}</dl></section>'


def html_das_inscritas(participantes):
    linhas = []
    for nome in nomes_em_ordem(participantes):
        pessoa = participantes[regras.chave(nome)]
        situacao = "pedido preenchido" if regras.pedido_preenchido(pessoa) else "pedido em branco"
        if pessoa["pin"] is None:
            situacao += ", PIN zerado"
        linhas.append(f"<tr><th scope=\"row\">{escape(nome)}</th><td>{situacao}</td></tr>")
    return f'<table class="inscritas"><tbody>{"".join(linhas)}</tbody></table>'


# --- entrada ----------------------------------------------------------------

def tela_de_entrada(estado):
    participantes = estado["participantes"]
    st.html('<p class="chamada">Amigo secreto de livros. Entre para deixar seu pedido e, depois do sorteio, '
            "ver quem você tirou.</p>")

    if participantes:
        st.subheader("Já tenho cadastro")
        nome = st.selectbox("Quem é você?", nomes_em_ordem(participantes), index=None,
                            placeholder="Escolha seu nome", key="entrar_quem")
        quem = regras.chave(nome) if nome else None
        if quem in participantes:
            if regras.precisa_de_pin(estado, quem):
                formulario_de_pin_novo(quem)
            else:
                formulario_de_pin(estado, quem)

    if regras.sorteio_feito(estado):
        st.caption("O sorteio já foi feito. Para entrar agora, fale com quem organiza.")
        return
    st.subheader("Primeira vez aqui")
    with st.form("form_cadastro", border=False):
        nome = st.text_input("Seu nome", max_chars=regras.MAX_NOME, key="novo_nome",
                             placeholder="Como o grupo te chama")
        pin = st.text_input("Crie um PIN de 4 números", type="password", max_chars=4, key="novo_pin")
        st.caption("É o PIN que protege o seu resultado. Não use o do cartão.")
        if st.form_submit_button("Cadastrar", key="btn_cadastrar", type="primary"):
            if gravar(lambda estado: regras.cadastrar(estado, nome, pin)):
                st.session_state["eu"] = regras.chave(nome)
                st.rerun()


def formulario_de_pin(estado, quem):
    with st.form("form_entrar", border=False):
        pin = st.text_input("Seu PIN de 4 números", type="password", max_chars=4, key="entrar_pin")
        if st.form_submit_button("Entrar", key="btn_entrar", type="primary"):
            errado = "PIN errado. Se esqueceu, peça para quem organiza zerar."
            if conferir_com_limite(quem, lambda: regras.conferir_pin(estado, quem, pin), errado):
                st.session_state["eu"] = quem
                st.rerun()


def formulario_de_pin_novo(quem):
    st.info("Seu PIN foi zerado por quem organiza. Crie um novo para entrar.")
    with st.form("form_pin_novo", border=False):
        pin = st.text_input("Novo PIN de 4 números", type="password", max_chars=4, key="pin_novo")
        if st.form_submit_button("Criar PIN e entrar", key="btn_definir_pin", type="primary"):
            if gravar(lambda estado: regras.definir_pin(estado, quem, pin)):
                st.session_state["eu"] = quem
                st.rerun()


def sair():
    for chave in ("eu", "revelado", "busca"):
        st.session_state.pop(chave, None)


# --- meu pedido -------------------------------------------------------------

def linha_de_livro(livro, rotulo, chave):
    """Um livro com um botão ao lado. Devolve True quando o botão é tocado."""
    with st.container(horizontal=True, wrap=False, vertical_alignment="center", gap="small"):
        st.html(html_do_livro(livro))
        return st.button(rotulo, key=chave, size="small")


def tela_do_pedido(estado, eu):
    pessoa = estado["participantes"][eu]

    with st.form("form_pedido", border=False):
        generos = st.pills("Gêneros que você curte", regras.GENEROS, selection_mode="multi",
                           default=pessoa["generos"], key="pedido_generos")
        recado = st.text_area("Recado para quem te tirar", value=pessoa["recado"],
                              max_chars=regras.MAX_RECADO, key="pedido_recado",
                              placeholder="Ex.: já tenho Duna; prefiro edição de bolso")
        if st.form_submit_button("Salvar gêneros e recado", key="btn_salvar_pedido", type="primary"):
            if gravar(lambda estado: regras.salvar_pedido(estado, eu, generos or [], recado), "Pedido salvo."):
                st.rerun()

    st.subheader("Livros que você quer ganhar")
    if not pessoa["livros"]:
        st.caption(f"Nenhum por enquanto. É opcional e cabem até {regras.MAX_LIVROS}; "
                   "se preferir surpresa, deixe só os gêneros.")
    for i, livro in enumerate(pessoa["livros"]):
        if linha_de_livro(livro, "Tirar", f"rem_{i}"):
            if gravar(lambda estado: regras.remover_livro(estado, eu, i), "Livro tirado da lista."):
                st.rerun()

    with st.form("form_busca", border=False):
        consulta = st.text_input("Buscar por título ou autor", key="busca_texto", placeholder="Ex.: Torto Arado")
        if st.form_submit_button("Buscar", key="btn_buscar"):
            st.session_state["busca"] = consulta.strip()
    if st.session_state.get("busca"):
        try:
            with st.spinner("Procurando nas bases de livros"):
                achados = buscar_livros(st.session_state["busca"])
        except livros.ErroDeBusca as erro:
            st.error(str(erro))
            del st.session_state["busca"]  # sem isto, cada toque na tela repetiria a busca que falhou
            achados = None
        if achados == []:
            st.info("Não achei nada com esse nome. Confira a grafia ou digite o livro à mão logo abaixo.")
        for i, livro in enumerate(achados or []):
            if linha_de_livro(livro, "Adicionar", f"add_{i}"):
                if gravar(lambda estado: regras.adicionar_livro(estado, eu, livro), "Entrou na sua lista."):
                    st.rerun()

    with st.expander("Não achou? Digite o livro à mão"):
        with st.form("form_manual", clear_on_submit=True, border=False):
            titulo = st.text_input("Título", max_chars=150, key="manual_titulo")
            autor = st.text_input("Autor, se souber", max_chars=100, key="manual_autor")
            if st.form_submit_button("Adicionar à lista", key="btn_manual"):
                manual = {"titulo": titulo, "autor": autor}
                if gravar(lambda estado: regras.adicionar_livro(estado, eu, manual), "Entrou na sua lista."):
                    st.rerun()


# --- quem eu tirei ----------------------------------------------------------

def tela_de_quem_eu_tirei(estado, eu):
    participantes = estado["participantes"]
    if not regras.sorteio_feito(estado):
        nomes = escape(", ".join(nomes_em_ordem(participantes)))
        st.html(f"<p>O sorteio ainda não aconteceu. Já entraram {len(participantes)}: {nomes}.</p>")
        st.caption("Enquanto isso, capriche no seu pedido na outra aba.")
        return

    tirei = regras.quem_tirei(estado, eu)
    if tirei not in participantes:
        st.warning("Você entrou depois do sorteio, então ainda não tem par. Avise quem organiza.")
        return
    if not st.session_state.get("revelado"):
        st.write("O nome só aparece quando você tocar no botão. Confira se não tem ninguém espiando.")
        if st.button("Revelar quem eu tirei", key="btn_revelar", type="primary"):
            st.session_state["revelado"] = True
            st.rerun()
        return

    pessoa = participantes[tirei]
    st.html(html_da_ficha(pessoa))
    if not pessoa["generos"]:
        return
    genero = st.pills("Ver ideias de livros de", pessoa["generos"], key="ideias_genero")
    if genero:
        try:
            with st.spinner("Procurando ideias"):
                sugestoes = ideias_de(genero)
        except livros.ErroDeBusca as erro:
            st.error(str(erro))
            return
        if not sugestoes:
            st.info("A base não trouxe ideias para esse gênero agora.")
        else:
            st.html('<div class="ideias">' + "".join(html_do_livro(livro) for livro in sugestoes) + "</div>")


# --- área de quem organiza --------------------------------------------------

def area_de_quem_organiza(estado):
    with st.expander("Área de quem organiza"):
        senha = segredo("SENHA_ADMIN")
        if not senha:
            st.write("Trancada: falta definir `SENHA_ADMIN` nos secrets do app.")
            return
        if not st.session_state.get("adm"):
            with st.form("form_adm", border=False):
                digitada = st.text_input("Senha de quem organiza", type="password", key="adm_senha")
                if st.form_submit_button("Abrir", key="btn_adm"):
                    confere = lambda: hmac.compare_digest(digitada.encode(), str(senha).encode())  # noqa: E731
                    # a chave em maiúsculas nunca coincide com a de uma participante (sempre minúsculas)
                    if conferir_com_limite("SENHA_ADMIN", confere, "Senha errada."):
                        st.session_state["adm"] = True
                        st.rerun()
            return
        painel_de_quem_organiza(estado)


def painel_de_quem_organiza(estado):
    participantes = estado["participantes"]
    sorteado = regras.sorteio_feito(estado)

    if isinstance(banco().backend, dados.Gist):
        st.caption("Dados gravados no Gist.")
    else:
        st.warning("Os dados estão num arquivo local, que some quando o app reinicia na nuvem. "
                   "Para valer, defina `GITHUB_TOKEN` e `GIST_ID` nos secrets.")

    st.subheader(f"Quem já entrou: {len(participantes)}")
    if participantes:
        st.html(html_das_inscritas(participantes))

    st.subheader("Sorteio")
    if sorteado:
        st.success("Sorteio feito. Cada pessoa já pode entrar e ver quem tirou.")
        confirma = st.checkbox("Quero desfazer o sorteio; todo mundo recebe outro par depois",
                               key="adm_confirma_desfazer")
        if st.button("Desfazer sorteio", key="btn_desfazer"):
            if not confirma:
                st.warning("Marque a caixa acima para confirmar.")
            elif gravar(regras.desfazer_sorteio, "Sorteio desfeito."):
                st.rerun()
    elif len(participantes) < regras.MIN_PARTICIPANTES:
        st.write(f"Para sortear precisa de pelo menos {regras.MIN_PARTICIPANTES} pessoas.")
    else:
        st.write("Cada pessoa tira a seguinte numa roda única, e nem esta área mostra os pares.")
        confirma = st.checkbox("Todo mundo já entrou; pode sortear", key="adm_confirma")
        if st.button("Sortear", key="btn_sortear", type="primary"):
            if not confirma:
                st.warning("Marque a caixa acima para confirmar.")
            elif gravar(regras.fazer_sorteio, "Sorteio feito."):
                st.rerun()

    if participantes:
        st.subheader("Ajustes")
        nome = st.selectbox("Pessoa", nomes_em_ordem(participantes), index=None,
                            placeholder="Escolha alguém", key="adm_quem")
        quem = regras.chave(nome) if nome else None
        if st.button("Zerar o PIN dela", key="btn_adm_pin"):
            if not quem:
                st.warning("Escolha a pessoa.")
            elif gravar(lambda estado: regras.redefinir_pin(estado, quem), "PIN zerado. A pessoa cria outro ao entrar."):
                st.rerun()
        if not sorteado:
            confirma = st.checkbox("Quero remover essa pessoa e o pedido dela", key="adm_confirma_remover")
            if st.button("Remover do grupo", key="btn_adm_remover"):
                if not quem:
                    st.warning("Escolha a pessoa.")
                elif not confirma:
                    st.warning("Marque a caixa acima para confirmar.")
                elif gravar(lambda estado: regras.remover_participante(estado, quem), "Pessoa removida."):
                    st.rerun()

    if st.button("Trancar a área", key="btn_adm_sair", type="tertiary"):
        del st.session_state["adm"]
        st.rerun()


# --- a página ---------------------------------------------------------------

st.set_page_config(page_title="Amigolivro", page_icon=":material/menu_book:", layout="centered")
st.html(AQUI / "estilo.css")
if "aviso" in st.session_state:
    st.toast(st.session_state.pop("aviso"))

st.title("Amigolivro")
try:
    estado = banco().ler()
except dados.ErroDeDados as erro:
    st.error(str(erro))
    st.stop()

eu = st.session_state.get("eu")
if eu not in estado["participantes"]:  # nunca entrou, ou foi removida por quem organiza
    sair()
    eu = None

if eu is None:
    tela_de_entrada(estado)
else:
    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        st.html(f'<p class="ola">Olá, {escape(estado["participantes"][eu]["nome"])}.</p>', width="content")
        if st.button("Sair", key="btn_sair", type="tertiary"):
            sair()
            st.rerun()
    aba_pedido, aba_tirei = st.tabs(
        ["Meu pedido", "Quem eu tirei"],
        default="Quem eu tirei" if regras.sorteio_feito(estado) else None,
    )
    with aba_pedido:
        tela_do_pedido(estado, eu)
    with aba_tirei:
        tela_de_quem_eu_tirei(estado, eu)

area_de_quem_organiza(estado)
