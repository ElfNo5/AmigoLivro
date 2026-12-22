# Amigolivro — desenho

Data: 2026-12-21 · Tamanho: projeto pequeno (um app Streamlit, três módulos de apoio)

## Para que serve

Leo e as amigas vão fazer um amigolivro (amigo secreto de livros). O app resolve
duas coisas num link só: o **sorteio de quem tira quem** e a **escolha dos
livros** — cada pessoa diz o que quer ganhar, por gênero e/ou por livro
específico, e quem a tirou vê esse pedido.

## Objetivos

- Um link que funciona no celular, sem ninguém precisar criar conta em lugar nenhum.
- Cada pessoa cadastra o próprio pedido: gêneros, livros específicos (buscados
  numa base de livros, com capa) e um recado livre.
- Sorteio secreto de verdade no uso normal: cada pessoa só vê quem ela tirou.
  O organizador participa e também não vê os pares.
- Quem tirou vê o pedido da pessoa e ideias de livros dos gêneros dela.

## Fora do escopo

- Contas, e-mail, notificações, pagamento.
- Restrições de sorteio (fulana não pode tirar sicrana).
- Vários grupos no mesmo app: é um grupo por deploy.
- Uso comercial (é pessoal; licenças comerciais das bases não entram na conta).

## O que seria um fracasso mesmo funcionando

- Alguém descobrir o par de outra pessoa só por usar o app.
- O Leo ver os pares sem querer ao conferir os dados.
- Os dados sumirem quando o app dormir ou reiniciar.
- A busca de livros travar o pedido: se a base não achar o livro, a pessoa
  precisa conseguir digitar à mão.

## Restrições encontradas

- Streamlit Community Cloud dorme após 12 h sem tráfego e o disco local volta ao
  estado do repositório a cada reinício → os dados moram fora do app.
- Open Library: sem chave, 1 requisição/s (3/s com User-Agent identificado).
- Google Books: exige chave de API (gratuita) em toda consulta.
- As buscas não puderam ser testadas ao vivo durante a construção; a leitura das
  respostas é defensiva e testada contra o formato documentado.

## Caminhos considerados

| Caminho | A favor | Contra |
|---|---|---|
| **Streamlit + Gist** (escolhido pelo Leo) | Um link para tudo; sorteio fica no servidor; só exige um token do GitHub | Dorme após 12 h: a primeira visita toca em "acordar" |
| GitHub Pages + Supabase | Sempre no ar, visual livre | Mais contas e peças; sorteio teria que virar função no banco |
| GitHub Pages sem banco | Zero configuração | Pedidos ficariam fora do site; organizador distribuiria os links |
| Página publicada no Claude | Pronta na hora | Amigas não conseguem salvar; a página não alcança bases externas |

## Como fica para quem usa

1. **Entrada.** Link no grupo. Cada pessoa entra com o nome e um PIN de 4
   dígitos que ela mesma cria.
2. **Meu pedido.** Marca gêneros, adiciona livros buscando por título ou autor
   (com capa) ou digitando à mão, e deixa um recado. Editável a qualquer
   momento, inclusive depois do sorteio.
3. **Sorteio.** Na área do organizador (com senha), o Leo vê quem já preencheu
   e aperta "Sortear". Roda única (A→B→C→…→A): ninguém se tira e a revelação
   presencial não empaca em duplas fechadas.
4. **Quem eu tirei.** Nome, gêneros, lista de desejos e recado da pessoa
   sorteada, mais ideias de livros daqueles gêneros puxadas da base.

## Decisões do Leo

- Streamlit + Gist.
- O fluxo acima, como descrito na conversa.

## Chamadas do construtor (aceitas junto com o desenho)

- Gênero **e** livro juntos, em vez de um ou outro.
- Open Library de saída; Google Books assume a busca quando houver chave.
- Visual de ficha de biblioteca: papel creme, letra de máquina de escrever,
  carimbo vermelho na revelação; sem caixinhas, sem gradiente, sem cantos
  arredondados.

## Chamadas do construtor (feitas na implementação)

- O Gist é criado à mão uma vez e seu ID vai nos secrets (`GIST_ID`): nada de
  descoberta automática, para não haver risco de o app criar um Gist novo a
  cada reinício.
- Os pares ficam embaralhados (base64) dentro do JSON: não é criptografia, é só
  para ninguém ler sem querer.
- PIN guardado como hash com sal (PBKDF2); 5 erros seguidos travam aquele nome
  por 1 minuto.
- Mínimo de 3 pessoas para sortear. O cadastro fecha depois do sorteio.
- O organizador pode: remover alguém (antes do sorteio), redefinir o PIN de
  quem esqueceu e desfazer o sorteio.
- Sem token configurado, o app grava num arquivo local — serve para rodar no
  computador — e avisa em vermelho que aquilo não sobrevive na nuvem.

## Fica a cargo de quem construir

Nomes de funções, organização interna dos módulos, texto exato da interface e
detalhes do CSS.
