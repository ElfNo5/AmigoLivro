"""Busca de livros: Open Library (sem chave) e Google Books (com chave)."""
import pytest
import requests

import livros
import regras
from livros import ErroDeBusca

OPEN_LIBRARY = "https://openlibrary.org/search.json"
GOOGLE_BOOKS = "https://www.googleapis.com/books/v1/volumes"


class Resposta:
    def __init__(self, status_code=200, corpo=None, json_quebrado=False):
        self.status_code = status_code
        self._corpo = corpo
        self._json_quebrado = json_quebrado

    def json(self):
        if self._json_quebrado:
            raise ValueError("não é JSON")
        return self._corpo


class HttpFalso:
    """No lugar de requests.get: responde por base e guarda cada chamada."""

    def __init__(self, openlibrary=None, google=None):
        self._respostas = {OPEN_LIBRARY: openlibrary, GOOGLE_BOOKS: google}
        self.chamadas = []

    def __call__(self, url, params=None, headers=None, timeout=None):
        self.chamadas.append({"url": url, "params": params, "headers": headers, "timeout": timeout})
        resposta = self._respostas[url]
        if callable(resposta):  # responde conforme os parâmetros da chamada
            resposta = resposta(params)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta

    def consultas(self):
        return [chamada["params"]["q"] for chamada in self.chamadas]

    def urls(self):
        return [chamada["url"] for chamada in self.chamadas]


def da_openlibrary(*docs):
    """Corpo de /search.json no formato documentado."""
    return Resposta(200, {"numFound": len(docs), "start": 0, "numFoundExact": True, "docs": list(docs)})


def do_google(*items):
    """Corpo de /volumes no formato documentado (sem "items" quando não há resultado)."""
    corpo = {"kind": "books#volumes", "totalItems": len(items)}
    if items:
        corpo["items"] = list(items)
    return Resposta(200, corpo)


MEIA_NOITE = {
    "key": "/works/OL20893640W",
    "title": "The Midnight Library",
    "author_name": ["Matt Haig"],
    "first_publish_year": 2020,
    "cover_i": 10313767,
    "editions": {
        "numFound": 1,
        "start": 0,
        "numFoundExact": True,
        "docs": [
            {
                "key": "/books/OL32847566M",
                "title": "A Biblioteca da Meia-Noite",
                "language": ["por"],
                "cover_i": 12345678,
            }
        ],
    },
}

TORTO_ARADO = {
    "kind": "books#volume",
    "id": "zyTCAlFPjgYC",
    "etag": "f0zKg75Mx/I",
    "selfLink": "https://www.googleapis.com/books/v1/volumes/zyTCAlFPjgYC",
    "volumeInfo": {
        "title": "Torto Arado",
        "authors": ["Itamar Vieira Junior"],
        "publisher": "Todavia",
        "publishedDate": "2019-05-02",
        "description": "Nas profundezas do sertão baiano...",
        "industryIdentifiers": [{"type": "ISBN_13", "identifier": "9786580309313"}],
        "pageCount": 264,
        "printType": "BOOK",
        "categories": ["Fiction"],
        "imageLinks": {
            "smallThumbnail": "http://books.google.com/books/content?id=zyTCAlFPjgYC&img=1&zoom=5",
            "thumbnail": "http://books.google.com/books/content?id=zyTCAlFPjgYC&img=1&zoom=1",
        },
        "language": "pt",
        "infoLink": "http://books.google.com.br/books?id=zyTCAlFPjgYC&dq=torto+arado&hl=&source=gbs_api",
        "canonicalVolumeLink": "https://books.google.com/books/about/Torto_Arado.html?hl=&id=zyTCAlFPjgYC",
    },
}


def test_assuntos_cobrem_todos_os_generos():
    assert set(livros.ASSUNTOS) == set(regras.GENEROS)


# --- Open Library -----------------------------------------------------------

@pytest.mark.parametrize("consulta", ["", "  ", "a", None])
def test_consulta_curta_nao_chama_a_rede(consulta):
    http = HttpFalso()

    assert livros.buscar(consulta, http=http) == []
    assert http.chamadas == []


def test_openlibrary_parametros_e_identificacao():
    http = HttpFalso(openlibrary=da_openlibrary())

    livros.buscar("  torto   arado ", http=http)

    (chamada,) = http.chamadas
    assert chamada["url"] == OPEN_LIBRARY
    assert chamada["params"]["q"] == "torto arado"
    assert chamada["params"]["lang"] == "pt"  # prefere a edição em português sem excluir as outras
    campos = chamada["params"]["fields"].split(",")
    for campo in ("key", "title", "author_name", "first_publish_year", "cover_i", "editions", "editions.title"):
        assert campo in campos
    assert chamada["headers"]["User-Agent"].startswith("Amigolivro")
    assert chamada["timeout"] > 0


def test_openlibrary_prefere_titulo_capa_e_link_da_edicao():
    http = HttpFalso(openlibrary=da_openlibrary(MEIA_NOITE))

    assert livros.buscar("biblioteca da meia-noite", http=http) == [
        {
            "titulo": "A Biblioteca da Meia-Noite",
            "autor": "Matt Haig",
            "ano": 2020,
            "capa": "https://covers.openlibrary.org/b/id/12345678-M.jpg",
            "link": "https://openlibrary.org/books/OL32847566M",
            "fonte": "openlibrary",
            "original": False,  # o título veio de uma edição em português
        }
    ]


def test_openlibrary_sem_edicao_usa_a_obra():
    obra = {k: v for k, v in MEIA_NOITE.items() if k != "editions"}
    http = HttpFalso(openlibrary=da_openlibrary(obra))

    assert livros.buscar("midnight library", http=http) == [
        {
            "titulo": "The Midnight Library",
            "autor": "Matt Haig",
            "ano": 2020,
            "capa": "https://covers.openlibrary.org/b/id/10313767-M.jpg",
            "link": "https://openlibrary.org/works/OL20893640W",
            "fonte": "openlibrary",
            "original": True,  # sem edição em português, fica o título da obra
        }
    ]


def test_openlibrary_edicao_sem_capa_usa_a_capa_da_obra():
    edicao = {"key": "/books/OL32847566M", "title": "A Biblioteca da Meia-Noite", "language": ["por"]}
    doc = {**MEIA_NOITE, "editions": {"numFound": 1, "start": 0, "numFoundExact": True, "docs": [edicao]}}
    http = HttpFalso(openlibrary=da_openlibrary(doc))

    (achado,) = livros.buscar("biblioteca da meia-noite", http=http)

    assert achado["titulo"] == "A Biblioteca da Meia-Noite"
    assert achado["capa"] == "https://covers.openlibrary.org/b/id/10313767-M.jpg"


def test_openlibrary_junta_ate_dois_autores():
    doc = {"key": "/works/OL1W", "title": "Good Omens", "author_name": ["Terry Pratchett", "Neil Gaiman", "Outro"]}
    http = HttpFalso(openlibrary=da_openlibrary(doc))

    (achado,) = livros.buscar("good omens", http=http)

    assert achado["autor"] == "Terry Pratchett, Neil Gaiman"


# --- Google Books -----------------------------------------------------------

def test_google_parametros_e_leitura():
    http = HttpFalso(google=do_google(TORTO_ARADO))

    achados = livros.buscar("torto arado", chave_google="minha-chave", http=http)

    (chamada,) = http.chamadas  # o Google respondeu: a Open Library nem é consultada
    assert chamada["url"] == GOOGLE_BOOKS
    assert chamada["params"]["q"] == "torto arado"
    assert chamada["params"]["key"] == "minha-chave"
    assert chamada["params"]["langRestrict"] == "pt"
    assert chamada["params"]["printType"] == "books"
    assert chamada["timeout"] > 0
    assert achados == [
        {
            "titulo": "Torto Arado",
            "autor": "Itamar Vieira Junior",
            "ano": 2019,
            "capa": "https://books.google.com/books/content?id=zyTCAlFPjgYC&img=1&zoom=1",
            "link": "https://books.google.com/books/about/Torto_Arado.html?hl=&id=zyTCAlFPjgYC",
            "fonte": "google",
            "original": False,
        }
    ]


@pytest.mark.parametrize(
    "data, ano",
    [("2019-05-02", 2019), ("1998", 1998), ("2001-03", 2001), ("s.d.", None), ("", None), (None, None), (1984, None)],
)
def test_google_ano_vem_do_comeco_da_data(data, ano):
    item = {"volumeInfo": {"title": "Qualquer", "publishedDate": data}}
    http = HttpFalso(google=do_google(item))

    (achado,) = livros.buscar("qualquer", chave_google="k", http=http)

    assert achado["ano"] == ano


def test_sem_chave_o_google_nao_e_consultado():
    http = HttpFalso(openlibrary=da_openlibrary(MEIA_NOITE), google=do_google(TORTO_ARADO))

    achados = livros.buscar("biblioteca", http=http)

    assert http.urls() == [OPEN_LIBRARY]
    assert [a["fonte"] for a in achados] == ["openlibrary"]


@pytest.mark.parametrize(
    "google",
    [
        Resposta(429, {"error": {"code": 429, "message": "Quota exceeded"}}),
        Resposta(403, {"error": {"code": 403, "message": "API key not valid"}}),
        Resposta(200, json_quebrado=True),
        requests.Timeout("demorou"),
        do_google(),  # respondeu, mas sem nenhum resultado
    ],
)
def test_google_falhando_ou_vazio_cai_para_a_openlibrary(google):
    http = HttpFalso(openlibrary=da_openlibrary(MEIA_NOITE), google=google)

    achados = livros.buscar("biblioteca da meia-noite", chave_google="k", http=http)

    assert http.urls() == [GOOGLE_BOOKS, OPEN_LIBRARY]
    assert [a["titulo"] for a in achados] == ["A Biblioteca da Meia-Noite"]


# --- falhas e dados estranhos -----------------------------------------------

@pytest.mark.parametrize(
    "openlibrary",
    [
        Resposta(500, {}),
        Resposta(429, {}),
        Resposta(200, json_quebrado=True),
        Resposta(200, ["não", "é", "objeto"]),
        requests.ConnectionError("sem rede"),
        requests.Timeout("demorou"),
    ],
)
def test_openlibrary_falhando_levanta_erro_de_busca(openlibrary):
    http = HttpFalso(openlibrary=openlibrary)

    with pytest.raises(ErroDeBusca):
        livros.buscar("torto arado", http=http)


def test_as_duas_bases_falhando_levanta_erro_sem_vazar_a_chave():
    http = HttpFalso(openlibrary=Resposta(500, {}), google=requests.ConnectionError("sem rede"))

    with pytest.raises(ErroDeBusca) as erro:
        livros.buscar("torto arado", chave_google="chave-secreta", http=http)

    assert "chave-secreta" not in str(erro.value)


def test_nenhum_resultado_devolve_lista_vazia():
    http = HttpFalso(openlibrary=da_openlibrary(), google=do_google())

    assert livros.buscar("xyzzy inexistente", chave_google="k", http=http) == []
    assert livros.buscar("xyzzy inexistente", http=http) == []


def test_registros_incompletos_da_openlibrary_nao_quebram():
    docs = [
        {},
        "lixo",
        None,
        {"key": "/works/OL1W", "author_name": ["Sem Título"]},
        {"title": "Só o título"},
        {"title": "Edições vazias", "editions": {"numFound": 0, "start": 0, "docs": []}},
        {"title": "Edições nulas", "editions": None, "author_name": None, "cover_i": None},
        {"title": "Capa inválida", "cover_i": -1, "key": 42, "first_publish_year": "1999"},
    ]
    http = HttpFalso(openlibrary=da_openlibrary(*docs))

    achados = livros.buscar("qualquer coisa", http=http)

    vazio = {"autor": "", "ano": None, "capa": None, "link": None, "fonte": "openlibrary", "original": True}
    assert achados == [
        {"titulo": "Só o título", **vazio},
        {"titulo": "Edições vazias", **vazio},
        {"titulo": "Edições nulas", **vazio},
        {"titulo": "Capa inválida", **vazio},
    ]


def test_resposta_da_openlibrary_sem_docs_devolve_vazio():
    http = HttpFalso(openlibrary=Resposta(200, {"numFound": 0, "start": 0, "docs": None}))

    assert livros.buscar("qualquer coisa", http=http) == []


def test_registros_incompletos_do_google_nao_quebram():
    items = [
        {},
        "lixo",
        {"volumeInfo": None},
        {"volumeInfo": {"authors": ["Sem Título"]}},
        {"volumeInfo": {"title": "Só o título"}},
        {"volumeInfo": {"title": "Campos nulos", "authors": None, "imageLinks": None, "publishedDate": None}},
        {"volumeInfo": {"title": "Capa estranha", "imageLinks": {"thumbnail": "javascript:alert(1)"}, "infoLink": 7}},
    ]
    http = HttpFalso(google=do_google(*items))

    achados = livros.buscar("qualquer coisa", chave_google="k", http=http)

    vazio = {"autor": "", "ano": None, "capa": None, "link": None, "fonte": "google", "original": False}
    assert achados == [
        {"titulo": "Só o título", **vazio},
        {"titulo": "Campos nulos", **vazio},
        {"titulo": "Capa estranha", **vazio},
    ]


def test_duplicados_saem():
    outra_edicao = {"key": "/works/OL999W", "title": "a biblioteca da MEIA-NOITE", "author_name": ["MATT HAIG"]}
    http = HttpFalso(openlibrary=da_openlibrary(MEIA_NOITE, outra_edicao))

    achados = livros.buscar("biblioteca da meia-noite", http=http)

    assert [a["link"] for a in achados] == ["https://openlibrary.org/books/OL32847566M"]


# --- ideias por gênero ------------------------------------------------------
# Primeiro o que tem edição em português. Se vier pouco (menos de seis), a lista é completada com o
# resto do mesmo assunto, que aparece com o título original.

def em_portugues(n):
    """Uma obra com edição em português no catálogo."""
    return {
        "key": f"/works/OL{n}W", "title": f"Original Title {n}", "author_name": [f"Autora {n}"],
        "editions": {"numFound": 1, "start": 0, "docs": [
            {"key": f"/books/OL{n}M", "title": f"Título em Português {n}", "language": ["por"]},
        ]},
    }


def so_no_original(n):
    """Uma obra que o catálogo só tem em inglês."""
    return {
        "key": f"/works/OL{n}W", "title": f"Original Title {n}", "author_name": [f"Autora {n}"],
        "editions": {"numFound": 1, "start": 0, "docs": [
            {"key": f"/books/OL{n}M", "title": f"Original Title {n}", "language": ["eng"]},
        ]},
    }


def catalogo(em_pt, sem_filtro):
    """A Open Library de mentira: responde uma coisa à consulta com language:por e outra à consulta sem ela."""
    return lambda params: em_pt if "language:por" in params["q"] else sem_filtro


def test_ideias_com_bastante_coisa_em_portugues_fazem_uma_consulta_so():
    seis = [em_portugues(n) for n in range(1, 7)]
    http = HttpFalso(openlibrary=catalogo(da_openlibrary(*seis), requests.ConnectionError("não era para chamar")))

    achados = livros.ideias("Fantasia", http=http)

    assert http.consultas() == ['subject:"fantasy" language:por']
    assert [a["titulo"] for a in achados] == [f"Título em Português {n}" for n in range(1, 7)]
    assert not any(a["original"] for a in achados)


def test_ideias_com_pouca_coisa_em_portugues_sao_completadas_com_o_resto_do_assunto():
    # o caso do "Pós-apocalíptico": o catálogo só tinha um livro com edição em português
    a_estrada = em_portugues(1)
    resto = [a_estrada, so_no_original(2), so_no_original(3), so_no_original(4)]  # a busca sem filtro repete o primeiro
    http = HttpFalso(openlibrary=catalogo(da_openlibrary(a_estrada), da_openlibrary(*resto)))

    achados = livros.ideias("Pós-apocalíptico", http=http)

    assert http.consultas() == ['subject:"post-apocalyptic fiction" language:por', 'subject:"post-apocalyptic fiction"']
    assert [a["titulo"] for a in achados] == [
        "Título em Português 1", "Original Title 2", "Original Title 3", "Original Title 4",
    ]
    assert [a["original"] for a in achados] == [False, True, True, True]


def test_ideias_nao_passam_de_doze():
    http = HttpFalso(openlibrary=catalogo(
        da_openlibrary(*[em_portugues(n) for n in range(1, 4)]),
        da_openlibrary(*[so_no_original(n) for n in range(10, 30)]),
    ))

    achados = livros.ideias("Fantasia", http=http)

    assert len(achados) == 12
    assert [a["titulo"] for a in achados[:3]] == [f"Título em Português {n}" for n in range(1, 4)]


def test_ideias_ficam_com_o_que_ja_tinham_se_o_complemento_falha():
    http = HttpFalso(openlibrary=catalogo(da_openlibrary(em_portugues(1)), requests.Timeout("demorou")))

    achados = livros.ideias("Fantasia", http=http)

    assert [a["titulo"] for a in achados] == ["Título em Português 1"]
    assert len(http.chamadas) == 2


def test_ideias_usam_o_complemento_quando_a_primeira_consulta_falha():
    http = HttpFalso(openlibrary=catalogo(Resposta(500, {}), da_openlibrary(so_no_original(2))))

    assert [a["titulo"] for a in livros.ideias("Fantasia", http=http)] == ["Original Title 2"]


def test_ideias_com_tudo_falhando_levantam_erro_de_busca():
    http = HttpFalso(openlibrary=Resposta(500, {}), google=requests.ConnectionError("sem rede"))

    with pytest.raises(ErroDeBusca) as erro:
        livros.ideias("Fantasia", chave_google="chave-secreta", http=http)

    assert "chave-secreta" not in str(erro.value)
    assert http.urls() == [GOOGLE_BOOKS, OPEN_LIBRARY, OPEN_LIBRARY]


def test_ideias_de_um_assunto_vazio_devolvem_lista_vazia():
    http = HttpFalso(openlibrary=da_openlibrary())

    assert livros.ideias("Fantasia", http=http) == []
    assert len(http.chamadas) == 2


def test_ideias_com_chave_e_bastante_coisa_no_google_param_nele():
    volumes = [{"volumeInfo": {"title": f"Livro {n}", "authors": ["Alguém"]}} for n in range(6)]
    http = HttpFalso(google=do_google(*volumes), openlibrary=requests.ConnectionError("não era para chamar"))

    achados = livros.ideias("Ficção científica", chave_google="k", http=http)

    (chamada,) = http.chamadas
    assert chamada["url"] == GOOGLE_BOOKS
    assert chamada["params"]["q"] == 'subject:"Science fiction"'
    assert chamada["params"]["langRestrict"] == "pt"
    assert len(achados) == 6


def test_ideias_com_chave_e_pouca_coisa_no_google_sao_completadas_pela_openlibrary():
    http = HttpFalso(
        google=do_google(TORTO_ARADO),
        openlibrary=catalogo(da_openlibrary(em_portugues(1)), da_openlibrary(so_no_original(2))),
    )

    achados = livros.ideias("Ficção científica", chave_google="k", http=http)

    assert http.urls() == [GOOGLE_BOOKS, OPEN_LIBRARY, OPEN_LIBRARY]
    assert [(a["titulo"], a["fonte"], a["original"]) for a in achados] == [
        ("Torto Arado", "google", False),
        ("Título em Português 1", "openlibrary", False),
        ("Original Title 2", "openlibrary", True),
    ]


def test_ideias_de_genero_desconhecido_nao_chama_a_rede():
    http = HttpFalso()

    with pytest.raises(ErroDeBusca):
        livros.ideias("Culinária marciana", http=http)

    assert http.chamadas == []
