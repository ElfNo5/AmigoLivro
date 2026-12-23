"""Quiz para quem não sabe o que pedir: seis perguntas, um perfil de leitura, gêneros sugeridos.

Cada resposta dá 2 pontos para um perfil e 1 para outro. Ganha o perfil com
mais pontos; no empate, o que aparece antes em PERFIS. O resultado sugere os
gêneros do perfil vencedor e os dois primeiros do segundo colocado.
"""

PERFIS = {
    "aventura": {
        "titulo": "Explora-mundos",
        "descricao": "Você lê para sair daqui: quanto mais mapa, magia e viagem, melhor.",
        "generos": ("Alta fantasia", "Fantasia urbana", "Romantasia", "Viagem no tempo", "Mitologia e releituras"),
    },
    "romance": {
        "titulo": "Coração de manteiga",
        "descricao": "Você torce pelo casal desde a primeira troca de olhares e não tem vergonha disso.",
        "generos": ("Romance contemporâneo", "Comédia romântica", "Romance de época", "Romantasia", "Romance esportivo"),
    },
    "detetive": {
        "titulo": "Detetive de sofá",
        "descricao": "Você desconfia de todo mundo no capítulo dois e adora acertar no último.",
        "generos": ("Suspense psicológico", "Mistério e policial", "Mistério aconchegante", "True crime", "Detetive clássico"),
    },
    "sombra": {
        "titulo": "Alma gótica",
        "descricao": "Casa velha, segredo de família e um arrepio na nuca: é aí que você se sente em casa.",
        "generos": ("Terror", "Terror gótico", "Fantasia sombria", "Dark romance", "Dark academia"),
    },
    "futuro": {
        "titulo": "Gente do futuro",
        "descricao": "Você gosta de histórias que perguntam e se o mundo fosse assim, de preferência dando errado.",
        "generos": ("Distopia", "Ficção científica", "Cyberpunk", "Pós-apocalíptico", "Ópera espacial"),
    },
    "ideias": {
        "titulo": "Cabeça nas ideias",
        "descricao": "Livro bom, para você, é o que muda um pensamento seu antes de acabar.",
        "generos": ("Filosofia", "Ensaios", "Psicologia", "Ciência e divulgação"),
    },
    "raiz": {
        "titulo": "Raiz brasileira",
        "descricao": "Você gosta de se reconhecer na página: o sotaque, a rua, a mesa de domingo.",
        "generos": ("Literatura brasileira", "Clássicos brasileiros", "Contos e crônicas", "Poesia", "Cordel"),
    },
    "cobertor": {
        "titulo": "Time cobertor",
        "descricao": "Você quer terminar o livro mais leve do que começou, com chá do lado.",
        "generos": ("Ficção de conforto", "Comédia romântica", "Mistério aconchegante", "Humor", "Fantasia aconchegante"),
    },
    "quadrinho": {
        "titulo": "Olho de quadrinho",
        "descricao": "Para você, história boa também se conta em desenho, quadro a quadro.",
        "generos": ("Mangá", "HQ e graphic novel", "Manhwa e webtoon", "Tirinhas"),
    },
    "real": {
        "titulo": "Curiosidade em pessoa",
        "descricao": "Nada te prende mais do que saber que aquilo aconteceu de verdade.",
        "generos": ("Biografia e memórias", "História", "True crime", "Viagem", "Jornalismo e reportagem"),
    },
}

# (texto da resposta, perfil que ganha 2 pontos, perfil que ganha 1)
PERGUNTAS = [
    {
        "pergunta": "Sábado livre, ninguém te chamando. Você…",
        "opcoes": [
            ("Maratona uma série de investigação até descobrir o culpado", "detetive", "sombra"),
            ("Sai sem rumo e volta com história para contar", "aventura", "real"),
            ("Fica de pijama, com chá e coberta, sem culpa nenhuma", "cobertor", "romance"),
            ("Cai num buraco de vídeos sobre um assunto aleatório", "ideias", "real"),
        ],
    },
    {
        "pergunta": "Qual cenário te dá vontade de entrar na história?",
        "opcoes": [
            ("Um castelo com mapa logo na primeira página", "aventura", "sombra"),
            ("Uma cidade de neon onde chove o tempo todo", "futuro", "quadrinho"),
            ("Uma cidadezinha do interior onde todo mundo se conhece", "raiz", "cobertor"),
            ("Uma mansão antiga com um quarto trancado", "sombra", "detetive"),
        ],
    },
    {
        "pergunta": "No grupo, você é quem…",
        "opcoes": [
            ("Shippa o casal antes de o casal saber", "romance", "cobertor"),
            ("Manda textão com teoria", "ideias", "detetive"),
            ("Responde com meme e figurinha", "quadrinho", "cobertor"),
            ("Conta um caso real que parece mentira", "real", "raiz"),
        ],
    },
    {
        "pergunta": "O final perfeito de um livro é…",
        "opcoes": [
            ("O beijo que demorou trezentas páginas", "romance", "aventura"),
            ("A reviravolta que te faz reler tudo", "detetive", "futuro"),
            ("Aquele que te deixa olhando para o teto, pensando na vida", "ideias", "raiz"),
            ("O que te faz dormir de luz acesa", "sombra", "futuro"),
        ],
    },
    {
        "pergunta": "Escolha uma trilha sonora para ler:",
        "opcoes": [
            ("MPB e violão", "raiz", "romance"),
            ("Sintetizador e batida eletrônica", "futuro", "quadrinho"),
            ("Trilha épica de filme", "aventura", "quadrinho"),
            ("Lo-fi com barulho de chuva", "cobertor", "ideias"),
        ],
    },
    {
        "pergunta": "Quanto de realidade você aguenta num livro?",
        "opcoes": [
            ("Nenhuma: quero dragão ou nave espacial", "aventura", "futuro"),
            ("Toda: se aconteceu de verdade, melhor ainda", "real", "ideias"),
            ("Um pouco, desde que venha com desenho", "quadrinho", "aventura"),
            ("A do Brasil já rende história demais", "raiz", "real"),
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


def resultado(respostas):
    if len(respostas) != len(PERGUNTAS):
        raise ValueError("o quiz precisa de uma resposta por pergunta")
    pontos = dict.fromkeys(PERFIS, 0)
    for pergunta, resposta in zip(PERGUNTAS, respostas):
        if not 0 <= resposta < len(pergunta["opcoes"]):
            raise ValueError("resposta fora das opções")
        _, principal, secundario = pergunta["opcoes"][resposta]
        pontos[principal] += 2
        pontos[secundario] += 1
    primeiro, segundo = sorted(PERFIS, key=lambda perfil: -pontos[perfil])[:2]  # sorted é estável: empate segue a ordem
    generos = list(PERFIS[primeiro]["generos"])
    generos += [g for g in PERFIS[segundo]["generos"] if g not in generos][:2]
    return {
        "perfil": PERFIS[primeiro]["titulo"],
        "descricao": PERFIS[primeiro]["descricao"],
        "generos": generos,
    }
