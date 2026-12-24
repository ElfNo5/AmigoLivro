"""Busca de livros em duas bases públicas.

- Open Library: sem chave; é a que funciona de saída.
- Google Books: só com chave de API; quando há chave, é consultado primeiro,
  e a Open Library vira o plano B se ele falhar ou não achar nada.

As duas devolvem registros incompletos com frequência, então a leitura
confere campo a campo e nunca presume que algo veio.

Cada livro devolvido diz em "original" se o título é o da obra (True) ou o de
uma edição em português (False). É só para a tela avisar; não é gravado.
"""
import requests

import regras

OPEN_LIBRARY = "https://openlibrary.org/search.json"
GOOGLE_BOOKS = "https://www.googleapis.com/books/v1/volumes"
_CAMPOS_OPEN_LIBRARY = (
    "key,title,author_name,first_publish_year,cover_i,"
    "editions,editions.key,editions.title,editions.language,editions.cover_i"
)
_USER_AGENT = "Amigolivro/1.0 (amigo secreto de livros; uso pessoal)"
_QUANTOS = 12
_MINIMO = 6  # com menos ideias em português do que isso, a lista é completada com o resto do assunto

# gênero (regras.GENEROS) -> (assunto na Open Library, assunto no Google Books)
ASSUNTOS = {
    "Romance": ("romance", "Romance"),
    "Romance contemporâneo": ("contemporary romance", "Contemporary romance"),
    "Romance de época": ("historical romance", "Historical romance"),
    "Comédia romântica": ("romantic comedy", "Romantic comedy"),
    "Dark romance": ("dark romance", "Dark romance"),
    "Romantasia": ("fantasy romance", "Fantasy romance"),
    "Fantasia": ("fantasy", "Fantasy"),
    "Alta fantasia": ("epic fantasy", "Epic fantasy"),
    "Fantasia urbana": ("urban fantasy", "Urban fantasy"),
    "Fantasia sombria": ("dark fantasy", "Dark fantasy"),
    "Ficção científica": ("science fiction", "Science fiction"),
    "Distopia": ("dystopias", "Dystopias"),
    "Cyberpunk": ("cyberpunk", "Cyberpunk"),
    "Pós-apocalíptico": ("post-apocalyptic fiction", "Post-apocalyptic"),
    "Viagem no tempo": ("time travel", "Time travel"),
    "Suspense e thriller": ("thriller", "Thrillers"),
    "Suspense psicológico": ("psychological thriller", "Psychological thriller"),
    "Mistério e policial": ("mystery", "Mystery"),
    "Mistério aconchegante": ("cozy mystery", "Cozy mystery"),
    "True crime": ("true crime", "True Crime"),
    "Terror": ("horror", "Horror"),
    "Terror gótico": ("gothic fiction", "Gothic fiction"),
    "Sobrenatural": ("paranormal fiction", "Paranormal"),
    "Clássicos": ("classic literature", "Classics"),
    "Clássicos brasileiros": ("brazilian literature", "Brazilian literature"),
    "Literatura brasileira": ("brazilian fiction", "Brazilian fiction"),
    "Literatura latino-americana": ("latin american fiction", "Latin American fiction"),
    "Literatura africana e afro-brasileira": ("african fiction", "African fiction"),
    "Literatura japonesa e coreana": ("japanese fiction", "Japanese fiction"),
    "Ficção literária": ("literary fiction", "Literary fiction"),
    "Ficção histórica": ("historical fiction", "Historical fiction"),
    "Realismo mágico": ("magic realism", "Magic realism"),
    "Drama familiar": ("family life", "Family life"),
    "Jovem adulto": ("young adult fiction", "Young Adult Fiction"),
    "New adult": ("new adult fiction", "New adult"),
    "Infantojuvenil": ("juvenile fiction", "Juvenile Fiction"),
    "Ficção de conforto": ("feel-good fiction", "Feel-good fiction"),
    "Humor": ("humor", "Humor"),
    "Poesia": ("poetry", "Poetry"),
    "Contos e crônicas": ("short stories", "Short stories"),
    "Teatro": ("drama", "Drama"),
    "HQ e graphic novel": ("graphic novels", "Comics & Graphic Novels"),
    "Mangá": ("manga", "Manga"),
    "Manhwa e webtoon": ("manhwa", "Manhwa"),
    "Não ficção": ("nonfiction", "Nonfiction"),
    "Biografia e memórias": ("biography", "Biography & Autobiography"),
    "História": ("history", "History"),
    "Filosofia": ("philosophy", "Philosophy"),
    "Psicologia": ("psychology", "Psychology"),
    "Ciência e divulgação": ("popular science", "Science"),
    "Autoajuda": ("self-help", "Self-Help"),
    "Negócios e finanças": ("business", "Business & Economics"),
    "Ensaios": ("essays", "Essays"),
    "Feminismo e sociedade": ("feminism", "Feminism"),
    "Viagem": ("travel", "Travel"),
    "Gastronomia": ("cooking", "Cooking"),
    "Espiritualidade": ("spirituality", "Spirituality"),
    "Arte e design": ("art", "Art"),
    "Romance LGBTQIA+": ("lgbtq romance", "LGBTQ romance"),
    "Romance esportivo": ("sports romance", "Sports romance"),
    "Romance sobrenatural": ("paranormal romance", "Paranormal romance"),
    "Mitologia e releituras": ("mythology", "Mythology"),
    "Fantasia aconchegante": ("cozy fantasy", "Cozy fantasy"),
    "Ópera espacial": ("space opera", "Space opera"),
    "Afrofuturismo": ("afrofuturism", "Afrofuturism"),
    "Detetive clássico": ("detective and mystery stories", "Detective and mystery stories"),
    "Noir": ("noir fiction", "Noir fiction"),
    "Espionagem": ("spy stories", "Espionage"),
    "Dark academia": ("dark academia", "Dark academia"),
    "Literatura portuguesa": ("portuguese literature", "Portuguese literature"),
    "Literatura russa": ("russian literature", "Russian literature"),
    "Literatura indígena": ("indigenous authors", "Indigenous literature"),
    "Autoficção": ("autobiographical fiction", "Autobiographical fiction"),
    "Aventura": ("adventure stories", "Adventure"),
    "Fábulas e contos de fadas": ("fairy tales", "Fairy tales"),
    "Poesia contemporânea": ("modern poetry", "Contemporary poetry"),
    "Cordel": ("literatura de cordel", "Literatura de cordel"),
    "Super-heróis": ("superheroes", "Superheroes"),
    "Tirinhas": ("comic strips", "Comic strips"),
    "Quadrinhos brasileiros": ("brazilian comics", "Brazilian comics"),
    "Light novel": ("light novels", "Light novels"),
    "Jornalismo e reportagem": ("journalism", "Journalism"),
    "Cartas e diários": ("diaries", "Diaries"),
    "Natureza e meio ambiente": ("nature", "Nature"),
    "Esportes": ("sports", "Sports"),
    "Música e cultura pop": ("music", "Music"),
    "Hobbies e faça você mesmo": ("handicraft", "Crafts & Hobbies"),
}


class ErroDeBusca(RuntimeError):
    """Nenhuma base respondeu; a mensagem vai direto para a tela."""


def buscar(consulta, chave_google=None, http=None):
    """Livros que batem com um título ou autor digitado. `http` é só para os testes."""
    consulta = " ".join((consulta or "").split())
    if len(consulta) < 2:
        return []
    return _nas_bases(consulta, consulta, chave_google, http)


def ideias(genero, chave_google=None, http=None):
    """Sugestões de livros de um gênero.

    Primeiro o que tem edição em português: no Google, se houver chave, e na Open Library. Os
    catálogos têm pouca coisa em português por assunto (um livro só, em alguns gêneros), então, se
    vierem menos de _MINIMO, a lista é completada com o resto do mesmo assunto, com o título original.
    Uma consulta que falha é pulada; só há erro se nenhuma trouxer nada.
    """
    if genero not in ASSUNTOS:
        raise ErroDeBusca("Não conheço esse gênero.")
    na_open_library, no_google = ASSUNTOS[genero]
    http = http or requests.get
    consultas = [
        lambda: _na_open_library(f'subject:"{na_open_library}" language:por', http),
        lambda: _na_open_library(f'subject:"{na_open_library}"', http),
    ]
    if chave_google:
        consultas.insert(0, lambda: _no_google(f'subject:"{no_google}"', chave_google, http))
    achados, falha = [], None
    for consulta in consultas:
        try:
            achados = _sem_repetidos(achados + consulta())
        except ErroDeBusca as erro:
            falha = erro
        if len(achados) >= _MINIMO:
            break
    if falha and not achados:
        raise falha
    return achados[:_QUANTOS]


def _nas_bases(consulta_open_library, consulta_google, chave_google, http):
    http = http or requests.get
    if chave_google:
        try:
            achados = _no_google(consulta_google, chave_google, http)
        except ErroDeBusca:
            achados = []
        if achados:
            return achados
    return _na_open_library(consulta_open_library, http)


def _baixar(http, url, params, headers=None):
    try:
        resposta = http(url, params=params, headers=headers, timeout=8)
        corpo = resposta.json() if resposta.status_code == 200 else None
    except (requests.RequestException, ValueError):
        corpo = None
    if not isinstance(corpo, dict):
        raise ErroDeBusca(
            "A busca de livros não respondeu agora. Tente de novo em instantes ou digite o livro à mão."
        )
    return corpo


def _na_open_library(consulta, http):
    corpo = _baixar(
        http,
        OPEN_LIBRARY,
        # lang=pt faz a base preferir a edição em português sem excluir as outras
        {"q": consulta, "lang": "pt", "limit": _QUANTOS, "fields": _CAMPOS_OPEN_LIBRARY},
        {"User-Agent": _USER_AGENT},
    )
    return _sem_repetidos(_da_open_library(doc) for doc in _lista(corpo.get("docs")))


def _no_google(consulta, chave, http):
    corpo = _baixar(
        http,
        GOOGLE_BOOKS,
        {"q": consulta, "key": chave, "langRestrict": "pt", "printType": "books", "maxResults": _QUANTOS},
    )
    return _sem_repetidos(_do_google(item) for item in _lista(corpo.get("items")))


def _da_open_library(doc):
    if not isinstance(doc, dict):
        return None
    edicoes = doc.get("editions")
    edicoes = _lista(edicoes.get("docs")) if isinstance(edicoes, dict) else []
    edicao = edicoes[0] if edicoes and isinstance(edicoes[0], dict) else {}
    titulo = _texto(edicao.get("title")) or _texto(doc.get("title"))
    if not titulo:
        return None
    capa = edicao.get("cover_i") or doc.get("cover_i")
    caminho = edicao.get("key") or doc.get("key")
    ano = doc.get("first_publish_year")
    return {
        "titulo": titulo,
        "autor": _autores(doc.get("author_name")),
        "ano": ano if isinstance(ano, int) else None,
        "capa": f"https://covers.openlibrary.org/b/id/{capa}-M.jpg" if isinstance(capa, int) and capa > 0 else None,
        "link": f"https://openlibrary.org{caminho}" if isinstance(caminho, str) and caminho.startswith("/") else None,
        "fonte": "openlibrary",
        "original": "por" not in _lista(edicao.get("language")),
    }


def _do_google(item):
    info = item.get("volumeInfo") if isinstance(item, dict) else None
    if not isinstance(info, dict):
        return None
    titulo = _texto(info.get("title"))
    if not titulo:
        return None
    imagens = info.get("imageLinks") if isinstance(info.get("imageLinks"), dict) else {}
    data = info.get("publishedDate")
    return {
        "titulo": titulo,
        "autor": _autores(info.get("authors")),
        "ano": int(data[:4]) if isinstance(data, str) and len(data) >= 4 and data[:4].isdecimal() else None,
        "capa": _https(imagens.get("thumbnail") or imagens.get("smallThumbnail")),
        "link": _https(info.get("canonicalVolumeLink") or info.get("infoLink")),
        "fonte": "google",
        "original": False,  # a consulta ao Google já pede só edições em português
    }


def _lista(valor):
    return valor if isinstance(valor, list) else []


def _texto(valor):
    return " ".join(valor.split()) if isinstance(valor, str) else ""


def _autores(valor):
    return ", ".join(nome for nome in map(_texto, _lista(valor)[:2]) if nome)


def _https(url):
    """O Google ainda devolve links http://; a tela só aceita https://."""
    if not isinstance(url, str):
        return None
    if url.startswith("http://"):
        url = "https://" + url[len("http://"):]
    return url if url.startswith("https://") else None


def _sem_repetidos(livros):
    vistos, unicos = set(), []
    for livro in livros:
        if livro is None:
            continue
        marca = (regras.chave(livro["titulo"]), regras.chave(livro["autor"]))
        if marca not in vistos:
            vistos.add(marca)
            unicos.append(livro)
    return unicos
