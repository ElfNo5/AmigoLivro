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
import navegador
import quiz
import regras

AQUI = Path(__file__).parent
ARQUIVO_LOCAL = "amigolivro_dados.json"
ROTULO_DO_RECADO = "Recado para quem te tirar"
ABAS = {"pedido": "Meu pedido", "quiz": "Quiz", "tirei": "Quem eu tirei"}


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
    if livro.get("original"):  # a busca não achou edição em português: o título pode estar em inglês
        aviso = "(título\u00a0original)"  # espaço que não quebra: o aviso desce inteiro para a linha de baixo
        detalhe = f"{detalhe} {aviso}" if detalhe else aviso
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
    return f'<section class="ficha"><dl>{corpo}</dl></section>'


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

def entrar_como(quem, antes=None):
    """Abre a sessão de `quem` (depois de `antes`, se houver) e manda o navegador lembrar dela."""
    def mudanca(estado):
        if antes:
            antes(estado)
        return regras.abrir_sessao(estado, quem)

    try:
        token = banco().alterar(mudanca)
    except (regras.ErroDeRegra, dados.ErroDeDados) as erro:
        st.error(str(erro))
        return
    st.session_state.update(eu=quem, token=token, guardar=token)
    st.rerun()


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
            entrar_como(regras.chave(nome or ""), antes=lambda estado: regras.cadastrar(estado, nome, pin))


def formulario_de_pin(estado, quem):
    with st.form("form_entrar", border=False):
        pin = st.text_input("Seu PIN de 4 números", type="password", max_chars=4, key="entrar_pin")
        if st.form_submit_button("Entrar", key="btn_entrar", type="primary"):
            errado = "PIN errado. Se esqueceu, peça para quem organiza zerar."
            if conferir_com_limite(quem, lambda: regras.conferir_pin(estado, quem, pin), errado):
                entrar_como(quem)


def formulario_de_pin_novo(quem):
    st.info("Seu PIN foi zerado por quem organiza. Crie um novo para entrar.")
    with st.form("form_pin_novo", border=False):
        pin = st.text_input("Novo PIN de 4 números", type="password", max_chars=4, key="pin_novo")
        if st.form_submit_button("Criar PIN e entrar", key="btn_definir_pin", type="primary"):
            entrar_como(quem, antes=lambda estado: regras.definir_pin(estado, quem, pin))


def esquecer_sessao():
    """Tira a pessoa desta sessão do Streamlit (o navegador é avisado à parte, por `esquecer`)."""
    for chave in ("eu", "token", "revelado", "busca", "pedido_recado", "rascunho_aplicado"):
        st.session_state.pop(chave, None)


# --- meu pedido -------------------------------------------------------------

def linha_de_livro(livro, rotulo, chave, na_lista=False):
    """Um livro com um botão ao lado. Devolve True quando o botão é tocado."""
    with st.container(horizontal=True, wrap=False, vertical_alignment="center", gap="small"):
        st.html(html_do_livro(livro))
        return st.button("Na lista" if na_lista else rotulo, key=chave, size="small", disabled=na_lista)


def ja_pediu(pessoa, livro):
    """O mesmo critério de regras.adicionar_livro: título e autor, sem ligar para acento ou maiúscula."""
    return any(
        regras.chave(outro["titulo"]) == regras.chave(livro["titulo"])
        and regras.chave(outro["autor"]) == regras.chave(livro["autor"])
        for outro in pessoa["livros"]
    )


def salvar_generos(eu, generos):
    return gravar(lambda estado: regras.salvar_pedido(estado, eu, generos, estado["participantes"][eu]["recado"]))


def salvar_recado(eu, recado):
    return gravar(lambda estado: regras.salvar_pedido(estado, eu, estado["participantes"][eu]["generos"], recado))


def ao_mudar_generos(eu):
    salvar_generos(eu, st.session_state["pedido_generos"])


def trocar_parte_dos_generos(eu, parte, marcados):
    """Dentro de `parte` (um grupo, ou o resultado de uma procura) ficam só os `marcados`; o resto não muda."""
    ja_tinha = banco().ler()["participantes"][eu]["generos"]
    salvar_generos(eu, [g for g in ja_tinha if g not in parte] + list(marcados))


def ao_mudar_grupo(eu, indice):
    trocar_parte_dos_generos(eu, list(regras.GRUPOS.values())[indice], st.session_state[f"grupo_{indice}"])


def ao_mudar_achados(eu, achados):
    trocar_parte_dos_generos(eu, achados, st.session_state["genero_achados"])


def ao_mudar_recado(eu):
    salvar_recado(eu, st.session_state["pedido_recado"])


def tela_do_pedido(estado, eu):
    pessoa = estado["participantes"][eu]
    st.caption("Tudo aqui é salvo na hora, sem botão. Pode fechar e voltar depois.")

    # Os seletores de gênero sempre mostram o que está gravado: se uma gravação falhar, a tela não mente.
    escolhidos = list(pessoa["generos"])
    if escolhidos:
        st.session_state["pedido_generos"] = escolhidos
        st.pills("Seus gêneros (toque num deles para tirar)", escolhidos, selection_mode="multi",
                 key="pedido_generos", on_change=ao_mudar_generos, args=(eu,))
    procura = st.text_input("Procurar gênero", key="genero_busca", placeholder="Ex.: distopia, mangá, poesia")
    achados = regras.procurar_generos(procura)
    if achados:
        st.session_state["genero_achados"] = [g for g in achados if g in escolhidos]
        st.pills("Toque para marcar", achados, selection_mode="multi", key="genero_achados",
                 on_change=ao_mudar_achados, args=(eu, achados))
    elif procura.strip():
        st.caption("Não achei um gênero com esse nome. A lista completa está logo abaixo.")
    with st.expander("Ver todos os gêneros, por estilo"):
        for indice, (grupo, do_grupo) in enumerate(regras.GRUPOS.items()):
            st.session_state[f"grupo_{indice}"] = [g for g in do_grupo if g in escolhidos]
            st.pills(grupo, do_grupo, selection_mode="multi", key=f"grupo_{indice}",
                     on_change=ao_mudar_grupo, args=(eu, indice))
    st.caption(f"Não sabe o que marcar? O Quiz sugere gêneros e livros em {len(quiz.PERGUNTAS)} perguntas.")

    # O recado gravado vai em `value`, e não pelo session_state: é esse valor que o navegador usa
    # quando monta o campo do zero. Vazio ali, o vazio voltava e era gravado por cima do recado.
    # Depois da chegada o campo é de quem digita; mudar `value` não mexe no que está escrito.
    st.text_area(ROTULO_DO_RECADO, value=pessoa["recado"], max_chars=regras.MAX_RECADO, key="pedido_recado",
                 placeholder="Ex.: já tenho Duna; prefiro edição de bolso",
                 on_change=ao_mudar_recado, args=(eu,))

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


# --- quiz -------------------------------------------------------------------
# As respostas ficam no endereço da página (?quiz=0213), então recarregar não perde o ponto.

def tela_do_quiz(estado, eu):
    pessoa = estado["participantes"][eu]
    respostas = quiz.respostas_do_texto(st.query_params.get("quiz"))
    total = len(quiz.PERGUNTAS)

    if len(respostas) < total:
        numero = len(respostas)
        pergunta = quiz.PERGUNTAS[numero]
        if numero == 0:
            st.write(f"Não sabe o que pedir? São {total} perguntas rápidas e sai o seu perfil de leitura, "
                     "com gêneros e livros para pôr no pedido.")
        st.progress(numero / total, text=f"Pergunta {numero + 1} de {total}")
        # A chave alterna a cada pergunta para o estilo.css fazer a pergunta nova chegar deslizando.
        with st.container(key="quiz_impar" if numero % 2 else "quiz_par"):
            st.subheader(pergunta["pergunta"])
            for indice, (texto, _, _) in enumerate(pergunta["opcoes"]):
                if st.button(texto, key=f"quiz_{numero}_{indice}", width="stretch"):
                    st.query_params["quiz"] = "".join(map(str, respostas + [indice]))
                    st.rerun()
        if numero and st.button("Voltar uma pergunta", key="quiz_voltar", type="tertiary"):
            st.query_params["quiz"] = "".join(map(str, respostas[:-1]))
            st.rerun()
        return

    saiu = quiz.resultado(respostas)
    generos = "".join(f"<li>{escape(genero)}</li>" for genero in saiu["generos"])
    st.html(
        '<section class="ficha"><p class="ficha-titulo">Seu perfil de leitura</p><dl>'
        f'<div class="linha"><dt>você é</dt><dd><span class="carimbo lilas">{escape(saiu["perfil"])}</span></dd></div>'
        f'<div class="linha"><dt>porque</dt><dd>{escape(saiu["descricao"])}</dd></div>'
        f'<div class="linha"><dt>com um pé em</dt><dd>{escape(saiu["segundo"])}</dd></div>'
        f'<div class="linha"><dt>combina com</dt><dd><ul class="sugeridos">{generos}</ul></dd></div>'
        "</dl></section>"
    )
    faltam = [genero for genero in saiu["generos"] if genero not in pessoa["generos"]]
    if not faltam:
        st.caption("Esses gêneros já estão no seu pedido.")
    elif st.button("Colocar esses gêneros no meu pedido", key="quiz_adotar", type="primary"):
        if salvar_generos(eu, pessoa["generos"] + faltam):
            st.session_state["aviso"] = "Gêneros no seu pedido."
            st.rerun()

    st.subheader("Livros para começar")
    for i, livro in enumerate(saiu["livros"]):
        if linha_de_livro(livro, "Quero", f"qlivro_{i}", na_lista=ja_pediu(pessoa, livro)):
            if gravar(lambda estado: regras.adicionar_livro(estado, eu, livro), "Entrou na sua lista."):
                st.rerun()

    genero = st.pills("Mais ideias, por gênero", saiu["generos"], key="quiz_ideias")
    if genero:
        try:
            with st.spinner("Procurando ideias"):
                sugestoes = ideias_de(genero)
        except livros.ErroDeBusca as erro:
            st.error(str(erro))
            sugestoes = None
        if sugestoes == []:
            st.info("A base não trouxe ideias para esse gênero agora.")
        for i, livro in enumerate(sugestoes or []):
            if linha_de_livro(livro, "Quero", f"qadd_{i}"):
                if gravar(lambda estado: regras.adicionar_livro(estado, eu, livro), "Entrou na sua lista."):
                    st.rerun()

    if st.button("Refazer o quiz", key="quiz_refazer", type="tertiary"):
        del st.query_params["quiz"]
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

pagina = st.container()
with st.container():  # a memória do navegador não tem nada visível; fica no fim da página
    token_do_navegador, rascunho = navegador.memoria(
        guardar=st.session_state.pop("guardar", None),
        esquecer=st.session_state.pop("esquecer", False),
        eu=st.session_state.get("eu"),
        rotulo_do_recado=ROTULO_DO_RECADO,
    )

with pagina:
    st.title("Amigolivro", anchor=False)
    try:
        estado = banco().ler()
    except dados.ErroDeDados as erro:
        st.error(str(erro))
        st.stop()

    eu = st.session_state.get("eu")
    if eu is None and token_do_navegador:  # voltou depois de recarregar ou de o app reiniciar
        eu = regras.quem_e(estado, token_do_navegador)
        if eu:
            st.session_state.update(eu=eu, token=token_do_navegador)
    if eu not in estado["participantes"]:  # nunca entrou, ou foi removida por quem organiza
        esquecer_sessao()
        eu = None

    # O recado digitado chega aqui um instante depois da última tecla, sem esperar a pessoa sair do campo.
    if eu and isinstance(rascunho, dict) and rascunho.get("quem") == eu:
        texto = str(rascunho.get("texto") or "")
        if texto != st.session_state.get("rascunho_aplicado"):
            st.session_state["rascunho_aplicado"] = texto
            if texto.strip() != estado["participantes"][eu]["recado"] and salvar_recado(eu, texto):
                estado = banco().ler()

    if eu is None:
        tela_de_entrada(estado)
    else:
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            st.html(f'<p class="ola">Olá, {escape(estado["participantes"][eu]["nome"])}.</p>', width="content")
            if st.button("Sair", key="btn_sair", type="tertiary"):
                token = st.session_state.get("token")
                gravar(lambda estado: regras.fechar_sessao(estado, eu, token))
                esquecer_sessao()
                st.session_state["esquecer"] = True
                st.rerun()

        # A aba fica no endereço da página (?aba=quiz) para a pessoa voltar ao mesmo lugar. Ela vai em
        # `default` pelo mesmo motivo do recado: é o que o navegador marca quando monta as abas do zero.
        pedida = st.query_params.get("aba")
        padrao = ABAS[pedida if pedida in ABAS else ("tirei" if regras.sorteio_feito(estado) else "pedido")]
        aba = st.segmented_control("Onde você quer ir", list(ABAS.values()), default=padrao, key="aba", required=True,
                                   label_visibility="collapsed", width="stretch") or padrao
        st.query_params["aba"] = next(slug for slug, rotulo in ABAS.items() if rotulo == aba)
        if aba == ABAS["pedido"]:
            tela_do_pedido(estado, eu)
        elif aba == ABAS["quiz"]:
            tela_do_quiz(estado, eu)
        else:
            tela_de_quem_eu_tirei(estado, eu)

    area_de_quem_organiza(estado)
