# Amigolivro

Amigo secreto de livros num link só: cada pessoa entra com nome e PIN, deixa o
pedido (gêneros, livros e um recado), quem organiza sorteia, e cada uma vê só
quem tirou, com o pedido da pessoa e ideias de livros dos gêneros dela.

Feito em Streamlit. Os dados moram num Gist secreto do GitHub, porque o disco
do Streamlit Community Cloud volta ao estado do repositório a cada reinício.

## Colocar no ar

Leva uns dez minutos. Você vai precisar de três valores: uma senha de
organizador, um token do GitHub e o ID de um Gist.

### 1. Crie o Gist dos dados

1. Abra <https://gist.github.com>.
2. Nome do arquivo: `amigolivro.json`. Conteúdo: `{}`.
3. Clique em **Create secret gist**.
4. O ID é o final do endereço: `gist.github.com/seu-usuario/ESTE-TRECHO`.

"Secreto" aqui quer dizer fora das listagens: quem tiver o endereço consegue
ler. Não compartilhe o link. Os pares do sorteio ficam embaralhados lá dentro,
então abrir o Gist para conferir não entrega ninguém.

### 2. Crie o token

1. No GitHub: foto de perfil → **Settings** → **Developer settings** →
   **Personal access tokens** → **Fine-grained tokens** → **Generate new token**.
2. Em permissões da conta (*Account permissions*), **Gists: Read and write**.
   Não precisa de mais nada.
3. Validade: escolha uma data depois da troca de presentes. Se o token vencer
   antes, o app para de gravar.
4. Copie o token (começa com `github_pat_`).

### 3. Suba o código para um repositório

Crie um repositório (pode ser privado) e ponha estes arquivos **na raiz** dele,
incluindo as pastas `.streamlit` e `static`. O Streamlit só lê o
`.streamlit/config.toml` da raiz, e é ele que carrega o visual.

### 4. Faça o deploy

1. Em <https://share.streamlit.io>, clique em **Create app** → **Yup, I have an app**.
2. Escolha o repositório, o branch e `app.py` como arquivo principal.
3. Abra **Advanced settings** e cole em **Secrets**:

   ```toml
   SENHA_ADMIN = "uma-senha-so-sua"
   GITHUB_TOKEN = "github_pat_..."
   GIST_ID = "o-id-do-gist"
   ```

4. **Save** e **Deploy**.

### 5. Confira antes de mandar no grupo

1. Abra o app, vá em **Área de quem organiza** e entre com a `SENHA_ADMIN`.
2. Tem que aparecer "Dados gravados no Gist." Se aparecer um aviso de arquivo
   local, `GITHUB_TOKEN` ou `GIST_ID` não chegaram: confira os secrets.
3. Faça um cadastro de teste e abra o Gist: o nome tem que estar lá. Depois
   remova o teste em **Ajustes**.
4. Busque um livro em **Meu pedido**. Essa parte não pôde ser testada ao vivo
   durante a construção (veja os limites abaixo).

## Como o grupo usa

| Passo | Quem | O que faz |
|---|---|---|
| 1 | Todo mundo | Abre o link, escreve o nome e cria um PIN de 4 números |
| 2 | Todo mundo | Em **Meu pedido**, marca gêneros, busca ou digita livros, deixa um recado. Quem não sabe o que pedir faz o **Quiz** |
| 3 | Quem organiza | Na área própria, vê quem já preencheu e aperta **Sortear** |
| 4 | Todo mundo | Em **Quem eu tirei**, toca em **Revelar** e vê a ficha da pessoa |

O sorteio é uma roda única (A tira B, B tira C, até fechar em A): ninguém se
tira, e na hora da revelação presencial a corrente não quebra em duplas
fechadas. Precisa de pelo menos 3 pessoas. Depois do sorteio o cadastro fecha,
mas o pedido continua editável.

### Nada se perde no meio do caminho

- **Tudo é salvo na hora**, sem botão: cada gênero marcado, cada livro, e o
  recado enquanto a pessoa ainda está digitando.
- **O navegador lembra de quem entrou.** Recarregar a página, perder o sinal ou
  o app reiniciar não pede o PIN de novo; a pessoa volta na mesma aba e, no
  quiz, na mesma pergunta. Isso vale por navegador: em outro aparelho ela entra
  com o PIN.
- **Em aparelho emprestado, use "Sair"**, que apaga essa lembrança.
- A ficha de quem você tirou sempre pede o toque em **Revelar** de novo, de
  propósito, para o nome não aparecer sozinho ao reabrir a página.

Na **Área de quem organiza** também dá para zerar o PIN de quem esqueceu,
remover alguém (antes do sorteio) e desfazer o sorteio. Ela nunca mostra os
pares.

## Busca de livros

De saída o app usa a [Open Library](https://openlibrary.org/developers/api), que
não pede chave. O Google Books costuma ter mais edições brasileiras, mas exige
uma chave gratuita. Se quiser:

1. Em <https://console.cloud.google.com>, crie um projeto, ative a **Books API**
   e crie uma **chave de API** em Credenciais.
2. Acrescente aos secrets: `GOOGLE_BOOKS_KEY = "AIza..."`.

Com a chave, o Google é consultado primeiro e a Open Library vira o plano B.
Em qualquer caso, quem não achar o livro pode digitá-lo à mão.

**Ideias por gênero.** O app pede primeiro os livros do assunto que têm edição
em português. Os catálogos têm pouca coisa assim (às vezes um livro só), então,
quando vêm menos de seis, a lista é completada com o resto do mesmo assunto,
até doze. Esses aparecem com o aviso "(título original)", porque o catálogo não
tem a edição em português deles; a tradução brasileira pode existir com outro
nome.

## Rodar no computador

```bash
pip install -r requirements.txt
streamlit run app.py
```

Sem secrets, os dados vão para `amigolivro_dados.json` na pasta e a área de
quem organiza fica trancada. Para abri-la, crie `.streamlit/secrets.toml` com
`SENHA_ADMIN = "..."`. Esse arquivo e o de dados já estão no `.gitignore`.

Testes: `pip install pytest` e depois `pytest`. Eles não usam rede.

## Limites conhecidos

- **O app dorme** depois de 12 horas sem visita. A primeira pessoa a abrir toca
  em "Yes, get this app back up!" e espera cerca de um minuto. Nada se perde.
- **A busca não foi testada contra as bases de verdade.** O ambiente em que o
  app foi construído não alcançava a Open Library nem o Google Books. A leitura
  das respostas é testada contra o formato documentado das duas, e as ideias
  por gênero dependem de como cada base cataloga os assuntos, então podem vir
  fracas para alguns gêneros.
- **O sigilo é de boa-fé.** Os pares ficam embaralhados, não criptografados:
  quem tem acesso ao Gist consegue decodificar se quiser. O PIN de 4 números
  segura curiosidade, não um ataque.
- **O que não volta depois de uma queda:** o texto digitado na busca de livros
  e no formulário de "digitar à mão" antes de tocar no botão.
- **PIN zerado:** quem escolher aquele nome primeiro cria o PIN novo. Avise a
  pessoa na hora em que zerar.
- **Um grupo por app.** Para outro grupo, faça outro deploy com outro Gist.

## O que tem em cada arquivo

| Arquivo | Para quê |
|---|---|
| `app.py` | As telas |
| `regras.py` | Cadastro, PIN, sessão, gêneros, pedido e sorteio, sem rede nem disco |
| `quiz.py` | As dez perguntas do quiz, os perfis e os livros que cada perfil indica |
| `navegador.py` | A memória do navegador: sessão lembrada e recado salvo enquanto se digita |
| `dados.py` | Gravação no Gist (ou em arquivo local) |
| `livros.py` | Busca na Open Library e no Google Books |
| `estilo.css`, `.streamlit/config.toml` | O visual "Docinho" (pastel, redondo) e as animações |
| `static/` | A fonte Fredoka (OFL), com a licença |
| `tests/` | 244 testes |
| `docs/superpowers/` | O desenho aprovado e o plano de implementação |
