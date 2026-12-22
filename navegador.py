"""Memória do navegador, para a pessoa voltar de onde parou.

Um componente sem nada visível que faz duas coisas no navegador de cada pessoa:

1. guarda o token de sessão no localStorage, para ela continuar dentro depois
   de recarregar a página ou de o app reiniciar;
2. manda ao servidor o recado que está sendo digitado, um instante depois de
   ela parar de digitar, sem esperar ela sair do campo.

O token fica no localStorage e não no endereço da página, de propósito: quem
copia o endereço para mandar a alguém não manda junto o próprio acesso.
"""
import streamlit as st

_JS = """
export default function (component) {
  const { data, setStateValue } = component;
  const CHAVE = "amigolivro.sessao";
  try {
    if (data.esquecer) localStorage.removeItem(CHAVE);
    if (data.guardar) localStorage.setItem(CHAVE, data.guardar);
    const atual = localStorage.getItem(CHAVE) || "";
    // O token que o servidor acabou de mandar não é devolvido: isso pediria uma execução
    // no meio da que está montando a página, e as abas ficavam sem nenhuma marcada.
    if (atual !== data.guardar) setStateValue("token", atual);
  } catch (erro) {
    setStateValue("token", "");
  }

  let espera;
  const ouvir = (evento) => {
    const campo = evento.target;
    if (!data.eu || !campo || campo.tagName !== "TEXTAREA") return;
    if (campo.getAttribute("aria-label") !== data.rotulo_do_recado) return;
    clearTimeout(espera);
    espera = setTimeout(() => setStateValue("rascunho", { quem: data.eu, texto: campo.value }), 1200);
  };
  document.addEventListener("input", ouvir, true);
  return () => document.removeEventListener("input", ouvir, true);
}
"""

_componente = st.components.v2.component("amigolivro_memoria", js=_JS)


def memoria(guardar=None, esquecer=False, eu=None, rotulo_do_recado=""):
    """Devolve (token guardado neste navegador ou None, rascunho do recado ou None).

    `guardar` grava um token novo; `esquecer` apaga o que houver. O rascunho
    vem como {"quem": chave de quem digitou, "texto": o recado até agora}.
    """
    resultado = _componente(
        key="memoria",
        data={"guardar": guardar, "esquecer": bool(esquecer), "eu": eu, "rotulo_do_recado": rotulo_do_recado},
        on_token_change=lambda: None,
        on_rascunho_change=lambda: None,
    )
    return resultado.token or None, resultado.rascunho
