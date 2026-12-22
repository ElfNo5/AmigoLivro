# Amigolivro Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Um app Streamlit em que cada pessoa do grupo cadastra seu pedido de livro (gêneros, livros, recado), o organizador sorteia em roda única e cada uma vê só quem tirou.

**Architecture:** Três módulos sem Streamlit (`regras.py` puro, `dados.py` para persistência, `livros.py` para as bases de livros) e um `app.py` que só desenha telas e chama os três. O estado inteiro é um dicionário JSON; `Dados` o mantém em memória, grava no Gist a cada mudança e serializa as gravações com uma trava.

**Tech Stack:** Python 3.11+, Streamlit (versão fixada na que foi testada), requests, pytest. Sem outras dependências.

**Spec:** `docs/superpowers/specs/2026-12-21-amigolivro-design.md`

## Global Constraints

- Toda mensagem que chega à tela é em português do Brasil.
- PIN: exatamente 4 dígitos. Mínimo de 3 pessoas para sortear. Cadastro fecha depois do sorteio.
- Os pares só aparecem na revelação da própria pessoa; nunca na área do organizador, em log ou em mensagem de erro.
- Pares gravados embaralhados (base64 do JSON); PIN gravado como `pbkdf2$<sal hex>$<hash hex>` (SHA-256, 100 000 iterações).
- Texto digitado por participante (nome, recado, título, autor) nunca vira HTML: sempre `html.escape` antes de entrar em marcação própria.
- Testes não fazem rede: GitHub e bases de livros entram por objetos falsos injetados.
- Dependências: só `streamlit` e `requests`.
- Visual: sem cantos arredondados, sem gradiente, sem cartões em caixa.
- Sem commits: o projeto ainda não é um repositório; quem publica é o Leo.

## Review Focus

1. **Mesmo nome escrito de outro jeito** (`"Ana"`, `" ana "`, `"Ána"`): é a mesma pessoa; o segundo cadastro é recusado com orientação para entrar com o PIN. → Task 1, `test_nome_repetido_com_acento_e_caixa_diferentes`.
2. **Registro incompleto vindo da base de livros** (sem autor, sem capa, sem `volumeInfo`): a busca devolve o que der e não quebra. → Task 3, `test_registros_incompletos_nao_quebram`.
3. **GitHub fora do ar ou token inválido na hora de gravar**: a pessoa vê erro e o estado em memória não muda (nada de "salvou" falso). → Task 2, `test_falha_ao_salvar_nao_muda_a_memoria`.
4. **Marcação colada em nome ou recado** (`<b>oi</b>`, `<script>`): aparece como texto na ficha de quem tirou. → Task 4, `test_revelacao_escapa_html`.
5. **Arquivo do Gist editado à mão e quebrado**: o app recusa carregar e não sobrescreve. → Task 2, `test_json_ilegivel_nao_e_sobrescrito`.

## Ajustes feitos na execução

Cortes decididos antes da Task 1, por não terem sido pedidos e não mudarem o desenho aprovado. Onde o texto abaixo os menciona, vale esta lista:

- Sem "combinados" (`definir_combinados`, `adm_combinados`, `btn_combinados`, chave `combinados` no estado).
- Sem `link_de_procura` e sem o parâmetro/secret `contato`/`CONTATO` (o User-Agent é fixo).
- Configuração só por `st.secrets`; sem variável de ambiente e sem `AMIGOLIVRO_ARQUIVO` (os testes trocam o diretório de trabalho).
- Sem tratamento de conteúdo `truncated` no Gist (só ocorre acima de 1 MB).
- `estado["sorteio"]` é `None` ou o texto embaralhado dos pares; `fazer_sorteio(estado, rng=None)` não recebe `agora`.

---

## File Structure

| Arquivo | Responsabilidade |
|---|---|
| `regras.py` | Estado, cadastro, PIN, pedido, sorteio, limite de tentativas. Sem I/O. |
| `dados.py` | Backends `Arquivo` e `Gist`; `Dados` (memória + trava + gravação). |
| `livros.py` | Busca por texto e ideias por gênero na Open Library e no Google Books. |
| `app.py` | Telas: entrada, Meu pedido, Quem eu tirei, área do organizador. |
| `estilo.css` | Visual de ficha de biblioteca. |
| `.streamlit/config.toml` | Tema base (claro, sem raio, cores). |
| `requirements.txt`, `.gitignore`, `README.md` | Deploy. |
| `tests/test_*.py` | Um arquivo de teste por módulo. |

### Task 1: Regras do jogo

**Files:** Create `regras.py`; Test `tests/test_regras.py`

**Interfaces — Produces:**

```python
GENEROS: tuple[str, ...]                      # 22 gêneros, mesmas chaves de livros.ASSUNTOS
MAX_LIVROS = 6; MAX_RECADO = 280; MAX_NOME = 30; MIN_PARTICIPANTES = 3
class ErroDeRegra(ValueError)                 # mensagem pronta para a tela
def estado_inicial() -> dict                  # {"versao":1,"combinados":"","participantes":{},"sorteio":None}
def chave(nome: str) -> str                   # sem acento, minúsculas, espaços colapsados
def cadastrar(estado, nome: str, pin: str) -> str            # devolve a chave
def conferir_pin(estado, quem: str, pin: str) -> bool
def precisa_de_pin(estado, quem: str) -> bool
def definir_pin(estado, quem: str, pin: str) -> None         # só quando precisa_de_pin
def redefinir_pin(estado, quem: str) -> None
def salvar_pedido(estado, quem: str, generos: list[str], recado: str) -> None
def adicionar_livro(estado, quem: str, livro: dict) -> None
def remover_livro(estado, quem: str, indice: int) -> None
def pedido_preenchido(participante: dict) -> bool
def remover_participante(estado, quem: str) -> None          # só antes do sorteio
def definir_combinados(estado, texto: str) -> None           # até 200 caracteres
def sortear(chaves: list[str], rng=None) -> dict[str, str]   # quem → quem ela tirou
def embaralhar(pares: dict[str, str]) -> str
def desembaralhar(texto: str) -> dict[str, str]
def fazer_sorteio(estado, rng=None, agora: str | None = None) -> None
def desfazer_sorteio(estado) -> None
def sorteio_feito(estado) -> bool
def quem_tirei(estado, quem: str) -> str | None
class Tentativas:
    def __init__(self, limite=5, espera=60.0, relogio=time.monotonic)
    def bloqueado(self, quem: str) -> float   # segundos restantes; 0 = liberado
    def errou(self, quem: str) -> None
    def acertou(self, quem: str) -> None
```

Participante: `{"nome", "pin", "generos": [], "livros": [], "recado": ""}`.
Livro: `{"titulo", "autor", "ano", "capa", "link", "fonte"}`; `capa` e `link` só são guardados se começarem com `https://`, senão viram `None`; `fonte` ∈ `openlibrary | google | manual`.

- [ ] **Step 1: testes que falham** em `tests/test_regras.py`:

```python
def test_chave_ignora_acento_caixa_e_espacos():      assert chave("  Ána   LAURA ") == "ana laura"
def test_cadastrar_guarda_nome_e_pin_com_hash():     # pin começa com "pbkdf2$" e não contém "1234"
def test_pin_precisa_ter_quatro_digitos():           # "123", "12345", "12a4", "" → ErroDeRegra
def test_nome_vazio_ou_longo_demais():               # "", "   ", "x"*31 → ErroDeRegra
def test_nome_repetido_com_acento_e_caixa_diferentes():  # "Ana" depois " ána " → ErroDeRegra
def test_conferir_pin():                             # certo True; errado False; desconhecida False
def test_redefinir_e_definir_pin():                  # após redefinir: precisa_de_pin True, conferir False; definir_pin volta a valer
def test_definir_pin_so_quando_redefinido():         # com PIN ativo → ErroDeRegra
def test_salvar_pedido_valida_genero_e_tamanho():    # gênero fora de GENEROS e recado de 281 → ErroDeRegra
def test_livro_sem_titulo_duplicado_e_limite():      # "" → erro; mesmo título/autor com outra caixa → erro; 7º → erro
def test_livro_descarta_link_inseguro():             # capa "javascript:x" e link "http://x" viram None
def test_remover_livro():
def test_sortear_e_uma_roda_unica():                 # para n em 3..12, 50 sementes: ninguém se tira, todo mundo dá e recebe 1, seguir os pares a partir de qualquer uma visita n pessoas
def test_sortear_com_menos_de_tres():                # ErroDeRegra
def test_embaralhar_vai_e_volta_e_esconde_os_nomes():  # "mariana" e "fernanda" não aparecem no texto
def test_fazer_sorteio_guarda_embaralhado():         # estado["sorteio"]["pares"] é str; quem_tirei devolve outra pessoa
def test_sorteio_fecha_cadastro_e_remocao():         # cadastrar e remover_participante → ErroDeRegra
def test_sortear_duas_vezes():                       # segundo fazer_sorteio → ErroDeRegra
def test_desfazer_sorteio_reabre():                  # sorteio_feito False; cadastrar volta a funcionar
def test_pedido_continua_editavel_depois_do_sorteio():
def test_tentativas_bloqueia_depois_de_cinco_erros():  # relógio falso: 5 erros → bloqueado ≈ 60; +61 s → 0; acertou zera
```

- [ ] **Step 2:** `python -m pytest tests/test_regras.py -q` → falha com `ModuleNotFoundError: regras`.
- [ ] **Step 3: implementar `regras.py`.** `sortear`: embaralha a lista e liga cada posição à seguinte (a última à primeira); `rng` padrão `random.SystemRandom()`. `chave`: `unicodedata.normalize("NFKD")`, remove combinantes, `casefold`, colapsa espaços.
- [ ] **Step 4:** `python -m pytest tests/test_regras.py -q` → tudo passa.

### Task 2: Dados

**Files:** Create `dados.py`; Test `tests/test_dados.py`

**Interfaces — Consumes:** `regras.estado_inicial`, `regras.ErroDeRegra`. **Produces:**

```python
ARQUIVO_NO_GIST = "amigolivro.json"
class ErroDeDados(RuntimeError)                 # mensagem pronta para a tela
class Arquivo:  nome = "arquivo local"
    def __init__(self, caminho)
    def carregar(self) -> str | None            # None se o arquivo não existe
    def salvar(self, texto: str) -> None
class Gist:     nome = "Gist"
    def __init__(self, token: str, gist_id: str, sessao=None)   # sessao: .get/.patch no estilo requests
    def carregar(self) -> str | None            # None se o Gist não tem ARQUIVO_NO_GIST
    def salvar(self, texto: str) -> None
class Dados:
    def __init__(self, backend)
    def ler(self) -> dict                       # cópia profunda
    def alterar(self, mudanca: Callable[[dict], T]) -> T
```

`Gist`: `GET/PATCH https://api.github.com/gists/{id}`, cabeçalhos `Authorization: Bearer`, `Accept: application/vnd.github+json`, `X-GitHub-Api-Version: 2022-11-28`, timeout 10 s. Conteúdo `truncated` → busca o `raw_url`. 401/403 → erro falando do token; 404 → erro falando do `GIST_ID`; exceção de rede → `ErroDeDados`.
`Dados.alterar`: sob trava — copia o estado, aplica `mudanca`, grava, só então troca o estado em memória. Texto `None`, vazio ou `{}` carrega como `estado_inicial()`; chaves ausentes são completadas.

- [ ] **Step 1: testes que falham** (sessão falsa que registra chamadas e devolve respostas com `status_code`, `json()`, `text`):

```python
def test_arquivo_vai_e_volta(tmp_path)
def test_arquivo_inexistente_devolve_none(tmp_path)
def test_gist_carrega_conteudo()                    # GET na URL certa com Bearer
def test_gist_sem_o_arquivo_devolve_none()
def test_gist_truncado_busca_raw_url()
def test_gist_salva_com_patch()                     # json == {"files": {"amigolivro.json": {"content": texto}}}
def test_gist_erros_viram_mensagem()                # 401 cita "token"; 404 cita "GIST_ID"; exceção de rede → ErroDeDados
def test_dados_comeca_vazio_com_none_vazio_ou_chaves()   # None, "", "{}" → estado_inicial()
def test_dados_completa_chaves_ausentes()           # '{"participantes": {}}' ganha "sorteio" e "combinados"
def test_alterar_grava_e_devolve_o_resultado()
def test_ler_devolve_copia()                        # mexer na cópia não muda o estado
def test_erro_de_regra_nao_grava()                  # backend.salvar não é chamado
def test_falha_ao_salvar_nao_muda_a_memoria()       # salvar levanta → ErroDeDados; ler() igual a antes
def test_json_ilegivel_nao_e_sobrescrito()          # carregar devolve "{quebrado" → ErroDeDados; salvar nunca chamado
def test_gravacoes_simultaneas_nao_se_perdem()      # 20 threads cadastrando → 20 participantes
```

- [ ] **Step 2:** `python -m pytest tests/test_dados.py -q` → falha com `ModuleNotFoundError: dados`.
- [ ] **Step 3: implementar `dados.py`.**
- [ ] **Step 4:** `python -m pytest tests/test_dados.py -q` → tudo passa.

### Task 3: Livros

**Files:** Create `livros.py`; Test `tests/test_livros.py`

**Interfaces — Produces:**

```python
class ErroDeBusca(RuntimeError)
ASSUNTOS: dict[str, tuple[str, str]]     # gênero → (assunto Open Library, assunto Google Books)
def buscar(consulta: str, chave_google=None, contato=None, http=requests.get) -> list[dict]
def ideias(genero: str, chave_google=None, contato=None, http=requests.get) -> list[dict]
def link_de_procura(titulo: str, autor: str = "") -> str
```

Cada item devolvido é um Livro (Task 1) com `fonte` `openlibrary` ou `google`.

- Open Library: `https://openlibrary.org/search.json`, params `q`, `lang=pt`, `limit=12`, `fields=key,title,author_name,first_publish_year,cover_i,editions,editions.key,editions.title,editions.language,editions.cover_i`; cabeçalho `User-Agent: Amigolivro/1.0 (<contato>)`. Título e capa vêm da edição (`editions.docs[0]`) quando existir, senão da obra. Capa: `https://covers.openlibrary.org/b/id/<id>-M.jpg`. Link: `https://openlibrary.org<key>`.
- Google Books: `https://www.googleapis.com/books/v1/volumes`, params `q`, `key`, `langRestrict=pt`, `maxResults=12`, `printType=books`. Capa: `imageLinks.thumbnail` (ou `smallThumbnail`) com `http://` trocado por `https://`. Ano: 4 primeiros dígitos de `publishedDate`.
- `buscar`: consulta com menos de 2 caracteres → `[]`. Com chave, tenta o Google; se falhar ou vier vazio, cai para a Open Library. Se a última fonte tentada falhar → `ErroDeBusca`.
- `ideias`: Open Library `q='subject:"<assunto>" language:por'`; Google `q='subject:"<assunto>"'`. Gênero desconhecido → `ErroDeBusca`.
- Resultados sem título são descartados; duplicados (mesmo título e autor) saem.
- Tabela `ASSUNTOS` (as chaves são `regras.GENEROS`, nesta ordem): Romance (romance / Romance) · Romance de época (historical romance / Historical romance) · Fantasia (fantasy / Fantasy) · Ficção científica (science fiction / Science fiction) · Distopia (dystopias / Dystopias) · Suspense e thriller (thriller / Thrillers) · Mistério e policial (mystery / Mystery) · Terror (horror / Horror) · Clássicos (classic literature / Classics) · Literatura brasileira (brazilian fiction / Brazilian fiction) · Jovem adulto (young adult fiction / Young Adult Fiction) · Ficção histórica (historical fiction / Historical fiction) · Poesia (poetry / Poetry) · Contos e crônicas (short stories / Short stories) · Biografia e memórias (biography / Biography & Autobiography) · História (history / History) · Filosofia (philosophy / Philosophy) · Autoajuda (self-help / Self-Help) · HQ e graphic novel (graphic novels / Comics & Graphic Novels) · Mangá (manga / Manga) · Infantojuvenil (juvenile fiction / Juvenile Fiction) · Não ficção (nonfiction / Nonfiction).

- [ ] **Step 1: testes que falham** (`http` falso que registra `url`, `params`, `headers` e devolve respostas montadas no formato documentado):

```python
def test_assuntos_cobrem_todos_os_generos()         # set(ASSUNTOS) == set(regras.GENEROS)
def test_consulta_curta_nao_chama_a_rede()
def test_openlibrary_parametros_e_user_agent()
def test_openlibrary_prefere_titulo_e_capa_da_edicao()
def test_openlibrary_sem_edicao_usa_a_obra()
def test_google_parametros_e_leitura()              # http→https na capa; ano de "2019-05-02" == 2019
def test_com_chave_usa_o_google_primeiro()
def test_google_falhando_cai_para_openlibrary()     # status 429 no Google → resultado da Open Library
def test_google_vazio_cai_para_openlibrary()
def test_tudo_falhando_levanta_erro_de_busca()      # status 500, exceção de rede e JSON inválido
def test_registros_incompletos_nao_quebram()        # docs sem author_name/cover_i/title; items sem volumeInfo
def test_duplicados_saem()
def test_ideias_monta_consulta_por_assunto()        # OL: 'subject:"fantasy" language:por'; Google: 'subject:"Fantasy"'
def test_ideias_genero_desconhecido()
def test_link_de_procura()                          # começa com https://www.google.com/search?q= e tem título e autor codificados
```

- [ ] **Step 2:** `python -m pytest tests/test_livros.py -q` → falha com `ModuleNotFoundError: livros`.
- [ ] **Step 3: implementar `livros.py`.**
- [ ] **Step 4:** `python -m pytest tests/test_livros.py -q` → tudo passa.

### Task 4: Telas

**Files:** Create `app.py`, `estilo.css`, `.streamlit/config.toml`; Test `tests/test_app.py`

**Interfaces — Consumes:** tudo das Tasks 1–3.

Configuração lida de `st.secrets` e, na falta, de variável de ambiente: `SENHA_ADMIN`, `GITHUB_TOKEN`, `GIST_ID`, `GOOGLE_BOOKS_KEY` (opcional), `CONTATO` (opcional), `AMIGOLIVRO_ARQUIVO` (caminho do arquivo local; padrão `amigolivro_dados.json`). Com `GITHUB_TOKEN` e `GIST_ID` → `Gist`; senão → `Arquivo`. Sem `SENHA_ADMIN` a área do organizador fica trancada e explica o que falta.

Telas e chaves de widget (os testes dependem delas):

- **Entrada:** `entrar_quem` (selectbox com os nomes + "Sou nova por aqui"), `entrar_pin`, `btn_entrar`; cadastro: `novo_nome`, `novo_pin`, `btn_cadastrar`; PIN redefinido: `pin_novo`, `btn_definir_pin`. Erros de PIN contam em `Tentativas`.
- **Meu pedido:** `pedido_generos` (pills, seleção múltipla), `pedido_recado`, `btn_salvar_pedido`; busca: `busca_texto`, `btn_buscar`, `add_<i>`; lista: `rem_<i>`; à mão: `manual_titulo`, `manual_autor`, `btn_manual`.
- **Quem eu tirei:** antes do sorteio, aviso com a contagem de inscritas; depois, `btn_revelar` e a ficha (HTML próprio com tudo escapado); ideias: `ideias_<i>` por gênero.
- **Organizador:** `adm_senha`, `btn_adm`; lista com nome e "pedido ok / pendente"; `adm_combinados`, `btn_combinados`; por pessoa `adm_pin_<chave>` e `adm_rem_<chave>`; `adm_confirma`, `btn_sortear`; depois do sorteio `adm_confirma_desfazer`, `btn_desfazer`. Mostra qual backend está em uso; se for arquivo local, aviso de que não sobrevive na nuvem.
- **Sair:** `btn_sair`.

- [ ] **Step 1: testes que falham** com `streamlit.testing.v1.AppTest` (arquivo local em `tmp_path` via `AMIGOLIVRO_ARQUIVO`, caches limpos a cada teste):

```python
def test_cadastro_entra_e_mostra_meu_pedido()
def test_pin_errado_nao_entra_e_certo_entra()
def test_salvar_pedido_grava_generos_e_recado()
def test_livro_a_mao_entra_na_lista()
def test_sem_senha_admin_a_area_fica_trancada()
def test_senha_admin_errada_nao_abre()
def test_sorteio_exige_tres_pessoas()
def test_sorteio_e_revelacao()                  # 3 pessoas; cada uma vê o nome de quem tirou e o recado dela
def test_organizador_nao_ve_os_pares()          # depois do sorteio, nenhum texto da área junta dois nomes como par
def test_revelacao_escapa_html()                # recado "<b>oi</b>" aparece como "&lt;b&gt;oi&lt;/b&gt;" na ficha
def test_pin_redefinido_pede_um_novo()
```

- [ ] **Step 2:** `python -m pytest tests/test_app.py -q` → falha (`app.py` não existe).
- [ ] **Step 3: implementar `app.py`, `estilo.css`, `.streamlit/config.toml`.** Busca de livros em `st.cache_data(ttl=3600)`; `Dados` e `Tentativas` em `st.cache_resource`.
- [ ] **Step 4:** `python -m pytest -q` → a suíte inteira passa.

### Task 5: Deploy e conferência

**Files:** Create `requirements.txt`, `.gitignore`, `README.md`

- [ ] **Step 1:** `requirements.txt` com `streamlit==<versão testada>` e `requests`; `.gitignore` com `.streamlit/secrets.toml`, `amigolivro_dados.json`, `__pycache__/`, `.pytest_cache/`.
- [ ] **Step 2:** `README.md`: criar o Gist secreto (`amigolivro.json` com `{}`), criar o token (fine-grained, permissão de conta **Gists: Read and write**), secrets, deploy no Streamlit Community Cloud, como rodar no computador, o que o organizador faz, limites conhecidos (app dorme após 12 h; buscas não testadas ao vivo).
- [ ] **Step 3:** `streamlit run app.py --server.headless true` sobe sem erro; percorrer cadastro → pedido → sorteio → revelação no app de pé e olhar as telas em largura de celular.
- [ ] **Step 4:** `python -m pytest -q` → tudo passa, saída sem avisos novos.
