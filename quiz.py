"""Quiz para quem não sabe o que pedir: dez perguntas, um perfil de leitura, gêneros e livros sugeridos.

Cada resposta dá 2 pontos para um perfil e 1 para outro. Todo perfil vale 2 pontos em quatro
respostas e 1 ponto em outras quatro, então nenhum sai na frente. Ganha quem tem mais pontos.
No empate, ganha quem foi escolhido de frente (2 pontos) mais vezes; se continuar empatado,
quem pontuou por último. A ordem dos perfis na lista não decide nada.

O resultado mostra o perfil vencedor e o segundo colocado, os gêneros do vencedor mais os dois
primeiros do segundo, e quatro livros: os três do vencedor e o primeiro do segundo.
"""

# Os livros estão com o título das edições brasileiras. O primeiro de cada perfil é o "cartão de visita":
# é ele que aparece quando o perfil fica em segundo lugar.
PERFIS = {
    "aventura": {
        "titulo": "Explora-mundos",
        "descricao": "Você lê para sair daqui: quanto mais mapa, magia e viagem, melhor.",
        "generos": ("Alta fantasia", "Fantasia urbana", "Romantasia", "Viagem no tempo", "Mitologia e releituras"),
        "livros": (("O Hobbit", "J. R. R. Tolkien"), ("Circe", "Madeline Miller"), ("Quarta Asa", "Rebecca Yarros")),
    },
    "romance": {
        "titulo": "Coração de manteiga",
        "descricao": "Você torce pelo casal desde a primeira troca de olhares e não tem vergonha disso.",
        "generos": ("Romance contemporâneo", "Comédia romântica", "Romance de época", "Romantasia", "Romance esportivo"),
        "livros": (
            ("Orgulho e Preconceito", "Jane Austen"),
            ("A Hipótese do Amor", "Ali Hazelwood"),
            ("Vermelho, Branco e Sangue Azul", "Casey McQuiston"),
        ),
    },
    "detetive": {
        "titulo": "Detetive de sofá",
        "descricao": "Você desconfia de todo mundo no capítulo dois e adora acertar no último.",
        "generos": ("Suspense psicológico", "Mistério e policial", "Mistério aconchegante", "True crime", "Detetive clássico"),
        "livros": (
            ("E Não Sobrou Nenhum", "Agatha Christie"),
            ("A Paciente Silenciosa", "Alex Michaelides"),
            ("O Clube do Crime das Quintas-Feiras", "Richard Osman"),
        ),
    },
    "sombra": {
        "titulo": "Alma gótica",
        "descricao": "Casa velha, segredo de família e um arrepio na nuca: é aí que você se sente em casa.",
        "generos": ("Terror", "Terror gótico", "Fantasia sombria", "Dark romance", "Dark academia"),
        "livros": (("Drácula", "Bram Stoker"), ("O Iluminado", "Stephen King"), ("A História Secreta", "Donna Tartt")),
    },
    "futuro": {
        "titulo": "Gente do futuro",
        "descricao": "Você gosta de histórias que perguntam e se o mundo fosse assim, de preferência dando errado.",
        "generos": ("Distopia", "Ficção científica", "Cyberpunk", "Pós-apocalíptico", "Ópera espacial"),
        "livros": (("1984", "George Orwell"), ("Duna", "Frank Herbert"), ("Jogos Vorazes", "Suzanne Collins")),
    },
    "ideias": {
        "titulo": "Cabeça nas ideias",
        "descricao": "Livro bom, para você, é o que muda um pensamento seu antes de acabar.",
        "generos": ("Filosofia", "Ensaios", "Psicologia", "Ciência e divulgação"),
        "livros": (
            ("O Mundo de Sofia", "Jostein Gaarder"),
            ("Sapiens: Uma Breve História da Humanidade", "Yuval Noah Harari"),
            ("Cosmos", "Carl Sagan"),
        ),
    },
    "raiz": {
        "titulo": "Raiz brasileira",
        "descricao": "Você gosta de se reconhecer na página: o sotaque, a rua, a mesa de domingo.",
        "generos": ("Literatura brasileira", "Clássicos brasileiros", "Contos e crônicas", "Poesia", "Cordel"),
        "livros": (
            ("Torto Arado", "Itamar Vieira Junior"),
            ("Capitães da Areia", "Jorge Amado"),
            ("Auto da Compadecida", "Ariano Suassuna"),
        ),
    },
    "cobertor": {
        "titulo": "Time cobertor",
        "descricao": "Você quer terminar o livro mais leve do que começou, com chá do lado.",
        "generos": ("Ficção de conforto", "Comédia romântica", "Mistério aconchegante", "Humor", "Fantasia aconchegante"),
        "livros": (
            ("A Casa no Mar Cerúleo", "TJ Klune"),
            ("Antes que o Café Esfrie", "Toshikazu Kawaguchi"),
            ("Anne de Green Gables", "L. M. Montgomery"),
        ),
    },
    "quadrinho": {
        "titulo": "Olho de quadrinho",
        "descricao": "Para você, história boa também se conta em desenho, quadro a quadro.",
        "generos": ("Mangá", "HQ e graphic novel", "Manhwa e webtoon", "Tirinhas"),
        "livros": (
            ("Persépolis", "Marjane Satrapi"),
            ("Fullmetal Alchemist", "Hiromu Arakawa"),
            ("Heartstopper", "Alice Oseman"),
        ),
    },
    "real": {
        "titulo": "Curiosidade em pessoa",
        "descricao": "Nada te prende mais do que saber que aquilo aconteceu de verdade.",
        "generos": ("Biografia e memórias", "História", "True crime", "Viagem", "Jornalismo e reportagem"),
        "livros": (("Eu Sou Malala", "Malala Yousafzai"), ("1808", "Laurentino Gomes"), ("A Sangue Frio", "Truman Capote")),
    },
}

# (texto da resposta, perfil que ganha 2 pontos, perfil que ganha 1)
# Ao mexer aqui, mantenha a conta: cada perfil aparece quatro vezes na segunda coluna e quatro na terceira.
PERGUNTAS = [
    {
        "pergunta": "Sábado livre, ninguém te chamando. Você…",
        "opcoes": [
            ("Maratona novela ou dorama torcendo pelo casal", "romance", "raiz"),
            ("Maratona série de investigação até achar o culpado", "detetive", "real"),
            ("Cai num buraco de vídeos sobre robôs e o fim do mundo", "futuro", "ideias"),
            ("Fica de pijama e coberta, com um anime de fundo", "cobertor", "quadrinho"),
        ],
    },
    {
        "pergunta": "Qual cenário te dá vontade de entrar na história?",
        "opcoes": [
            ("Um reino com mapa logo na primeira página", "aventura", "futuro"),
            ("Um café onde dois estranhos vivem se esbarrando", "romance", "cobertor"),
            ("Uma mansão antiga com um quarto trancado", "sombra", "detetive"),
            ("Uma cidadezinha onde todo mundo se conhece", "raiz", "cobertor"),
        ],
    },
    {
        "pergunta": "No grupo de amigos, você é quem…",
        "opcoes": [
            ("Descobre a fofoca antes de todo mundo", "detetive", "real"),
            ("Escolhe o filme de terror e ri de quem grita", "sombra", "aventura"),
            ("Manda textão com teoria às duas da manhã", "ideias", "futuro"),
            ("Responde tudo com meme e figurinha", "quadrinho", "cobertor"),
        ],
    },
    {
        "pergunta": "Escolha uma companhia para ler do seu lado:",
        "opcoes": [
            ("Um vira-lata caramelo roncando no seu pé", "cobertor", "raiz"),
            ("Um robozinho de desenho animado que te segue pela casa", "quadrinho", "futuro"),
            ("Um dragão pequeno, que cabe na estante", "aventura", "quadrinho"),
            ("Um corvo que te encara da janela", "sombra", "detetive"),
        ],
    },
    {
        "pergunta": "Escolha uma trilha sonora para ler:",
        "opcoes": [
            ("Violino dramático, à luz de velas", "sombra", "romance"),
            ("Sintetizador e batida eletrônica", "futuro", "quadrinho"),
            ("MPB e violão", "raiz", "romance"),
            ("Um podcast de história (eu sei, não é música)", "real", "ideias"),
        ],
    },
    {
        "pergunta": "Qual passeio é a sua cara?",
        "opcoes": [
            ("Sarau na praça, com pastel de feira na mão", "raiz", "ideias"),
            ("Cafeteria com um gato dormindo na vitrine", "cobertor", "romance"),
            ("Museu, lendo todas as plaquinhas", "real", "ideias"),
            ("Escape room, correndo contra o relógio", "detetive", "aventura"),
        ],
    },
    {
        "pergunta": "O que te faz levar um livro na hora?",
        "opcoes": [
            ("A promessa de mudar meu jeito de ver alguma coisa", "ideias", "real"),
            ("Saber que a história se passa num Brasil que eu conheço", "raiz", "real"),
            ("A arte: se é bonito de folhear, já é meu", "quadrinho", "aventura"),
            ("Ouvir que são inimigos que acabam se apaixonando", "romance", "sombra"),
        ],
    },
    {
        "pergunta": "Que protagonista te ganha?",
        "opcoes": [
            ("Gente de verdade, com nome, sobrenome e foto no meio do livro", "real", "raiz"),
            ("Alguém comum que descobre um destino enorme", "aventura", "futuro"),
            ("A pessoa mais esperta da sala, que repara em tudo", "detetive", "sombra"),
            ("Alguém cheio de dúvidas, que pensa mais do que age", "ideias", "sombra"),
        ],
    },
    {
        "pergunta": "Quanto de realidade você aguenta num livro?",
        "opcoes": [
            ("Um pouco, desde que venha com desenho", "quadrinho", "aventura"),
            ("Toda: se aconteceu de verdade, melhor ainda", "real", "detetive"),
            ("Só o bastante para eu acreditar no casal", "romance", "cobertor"),
            ("A de daqui a cem anos, de preferência dando errado", "futuro", "sombra"),
        ],
    },
    {
        "pergunta": "O final perfeito de um livro é…",
        "opcoes": [
            ("Descobrir que nada naquele mundo era o que parecia", "futuro", "detetive"),
            ("O que me deixa olhando para o teto, pensando na vida", "ideias", "raiz"),
            ("Todo mundo bem, com bolo na mesa", "cobertor", "romance"),
            ("A batalha final, com o grupo todo reunido", "aventura", "quadrinho"),
        ],
    },
]


def respostas_do_texto(texto):
    """Lê as respostas guardadas no endereço da página ("0213"), parando no primeiro caractere estranho."""
    respostas = []
    for caractere, pergunta in zip(texto or "", PERGUNTAS):
        if caractere not in "0123"[: len(pergunta["opcoes"])]:
            break
        respostas.append(int(caractere))
    return respostas


def _colocacao(respostas):
    """Os perfis do mais forte para o mais fraco: pontos, depois escolhas de frente, depois quem pontuou por último."""
    pontos = dict.fromkeys(PERFIS, 0)
    de_frente = dict.fromkeys(PERFIS, 0)
    ultima_vez = dict.fromkeys(PERFIS, (-1, 0))  # (número da pergunta, 1 se foi de frente)
    for numero, (pergunta, resposta) in enumerate(zip(PERGUNTAS, respostas)):
        if not 0 <= resposta < len(pergunta["opcoes"]):
            raise ValueError("resposta fora das opções")
        _, principal, secundario = pergunta["opcoes"][resposta]
        pontos[principal] += 2
        de_frente[principal] += 1
        ultima_vez[principal] = (numero, 1)
        pontos[secundario] += 1
        ultima_vez[secundario] = (numero, 0)
    return sorted(PERFIS, key=lambda perfil: (pontos[perfil], de_frente[perfil], ultima_vez[perfil]), reverse=True)


def resultado(respostas):
    if len(respostas) != len(PERGUNTAS):
        raise ValueError("o quiz precisa de uma resposta por pergunta")
    primeiro, segundo = (PERFIS[perfil] for perfil in _colocacao(respostas)[:2])
    generos = list(primeiro["generos"])
    generos += [genero for genero in segundo["generos"] if genero not in generos][:2]
    return {
        "perfil": primeiro["titulo"],
        "descricao": primeiro["descricao"],
        "segundo": segundo["titulo"],
        "generos": generos,
        "livros": [{"titulo": titulo, "autor": autor} for titulo, autor in (*primeiro["livros"], segundo["livros"][0])],
    }
