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

## Segunda rodada (2026-12-22), pedida pelo Leo

1. **Não perder nada em queda ou reinício, e voltar do mesmo lugar.** Tudo é
   gravado na hora (gêneros, livros, recado enquanto se digita). O navegador
   guarda um token de sessão no localStorage (no servidor fica só o resumo),
   e a aba e as respostas do quiz ficam no endereço da página.
2. **Gêneros melhores.** De 22 para 58, em 8 grupos, com procura que ignora
   acento. Os 22 nomes antigos continuam válidos, porque já estão gravados.
3. **Quiz.** Seis perguntas, dez perfis, e o resultado sugere gêneros e livros
   que entram no pedido com um toque.

Chamadas do construtor: o token fica no localStorage e não no endereço, para
quem copia o link não mandar junto o próprio acesso; a ficha de quem você
tirou não é lembrada e pede "Revelar" de novo a cada visita.

## Terceira rodada (2026-12-22): visual "Docinho"

O Leo pediu uma interface mais fofa e fluida e escolheu, entre três esboços, a
direção "Docinho": fundo rosado com bolinhas, tudo redondo, letra Fredoka,
rosa-framboesa nos botões e lilás no quiz. Isso substitui o visual de ficha de
biblioteca descrito acima.

- Movimento: todo botão afunda ao toque; a pergunta seguinte do quiz chega
  deslizando e a barra enche aos poucos; o nome sorteado aparece como um
  adesivo que gruda, com dois corações que escapam. Quem pede menos movimento
  no aparelho fica só com a troca de cor e um aparecer simples.
- O rosa dos botões e links (#b03560) é mais escuro que o do esboço para o
  texto passar de 4,5:1 de contraste.
- Realce ao passar o mouse só existe onde há mouse: no celular ele "gruda"
  depois do toque e a opção seguinte do quiz pareceria já escolhida.

### Correção feita junto

Na versão da segunda rodada, ao entrar, o navegador às vezes montava os campos
do zero no meio de uma execução. O campo do recado nascia vazio, o vazio
voltava ao servidor e era gravado por cima do recado; as abas ficavam sem
nenhuma marcada. Em 24 entradas seguidas: 14 recados apagados e 7 vezes sem
aba marcada. Agora o recado e a aba vão como valor inicial do próprio campo
(`value` e `default`), e o componente do navegador não devolve mais o token
que acabou de receber. Nas mesmas 24 entradas: nenhum recado apagado, nenhuma
aba sem marca, inclusive com a corrida mantida de propósito.

## Quarta rodada (2026-12-23): mais gêneros

De 58 para 87 gêneros, nos mesmos 8 grupos. A ideia foi preencher prateleiras
que faltavam (romance LGBTQIA+, mitologia e releituras, dark academia, cordel,
tirinhas, literatura indígena, jornalismo), não só aumentar a lista. Os 58
nomes anteriores continuam iguais, porque já estão gravados. Nove dos dez
perfis do quiz ganharam um gênero novo, e o resultado passa a sugerir até 7.

## Quinta rodada (2026-12-24): quiz melhor

O Leo pediu "melhora o quiz", sem detalhar. Medi o quiz antes de mexer:

- "Explora-mundos" saía em 29,7% das 4.096 combinações de respostas e
  "Curiosidade em pessoa" em 4,0%: os perfis não tinham a mesma quantidade de
  respostas a favor.
- 32% dos resultados eram empate, decidido pela ordem dos perfis na lista.

O que mudou:

1. **Dez perguntas em vez de seis.** Cada perfil vale 2 pontos em quatro
   respostas e 1 ponto em outras quatro. Nas 1.048.576 combinações possíveis,
   cada perfil sai entre 8,7% e 11,2% das vezes.
2. **Empate decidido pelas respostas:** ganha quem foi escolhido de frente mais
   vezes; se continuar, quem pontuou por último.
3. **Segundo colocado no resultado** ("com um pé em"), que explica os dois
   gêneros a mais.
4. **Quatro livros no resultado**, em português e sem depender da busca: três do
   perfil e um do segundo colocado, com botão "Quero". Livro que já está na
   lista aparece como "Na lista".
5. Os botões pequenos ao lado de um livro passaram de 26 para 44 px de altura.

### Correção feita junto: toque perdido

O componente do navegador avisava o servidor do token guardado na primeira
execução depois de entrar, isto é, junto com o primeiro toque da pessoa, e o
toque se perdia: 2 de 20 vezes. Agora ele avisa uma vez por mudança (página
aberta com sessão guardada, entrar, sair) e nunca depois: 0 de 40. Com isso o
primeiro toque depois de um reinício do servidor também vale (6 de 6).
Descoberta no caminho: quando o servidor reinicia, a página só reconecta; ela
não roda de novo até o primeiro toque.

## Sexta rodada (2026-12-24): ideias por gênero vinham com pouquíssimos livros

O Leo mostrou "Pós-apocalíptico" trazendo um livro só ("A Estrada"). A consulta
pedia o assunto restrito a obras com edição em português (`language:por`), e a
Open Library tem pouca coisa catalogada assim.

- As ideias agora são montadas em etapas: Google (se houver chave), Open Library
  com edição em português e, se ainda houver menos de seis, Open Library sem o
  filtro de idioma. Para em doze. Uma etapa que falha é pulada.
- Cada livro leva a marca `original` (título da obra, sem edição em português
  no catálogo) e a tela mostra "(título original)" ao lado do autor. A marca
  não é gravada no pedido.
- Escolha feita: completar com o mesmo assunto no título original, em vez de
  alargar o assunto para manter tudo em português. Para a pessoa que vai
  comprar, um livro certo do gênero com o nome em inglês serve mais do que um
  livro em português de um gênero vizinho.
- Não conferido contra a Open Library de verdade (o ambiente não a alcança);
  conferido contra um catálogo de mentira no formato documentado.
