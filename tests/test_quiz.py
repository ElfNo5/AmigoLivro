"""O quiz que dá um perfil de leitura, gêneros e livros para quem não sabe o que pedir."""
import collections
import random

import pytest

import quiz
import regras

TITULOS = {chave: perfil["titulo"] for chave, perfil in quiz.PERFIS.items()}


def test_dez_perguntas_com_quatro_respostas():
    assert len(quiz.PERGUNTAS) == 10
    assert all(len(pergunta["opcoes"]) == 4 for pergunta in quiz.PERGUNTAS)


def test_todo_perfil_tem_a_mesma_chance_de_pontuar():
    # Na versão de seis perguntas um perfil valia 2 pontos em quatro respostas e os outros em duas ou três:
    # ele saía em 30% das combinações. Agora cada um vale 2 pontos em quatro respostas e 1 ponto em outras quatro.
    de_frente = collections.Counter(principal for p in quiz.PERGUNTAS for _, principal, _ in p["opcoes"])
    de_lado = collections.Counter(secundario for p in quiz.PERGUNTAS for _, _, secundario in p["opcoes"])

    assert de_frente == dict.fromkeys(quiz.PERFIS, 4)
    assert de_lado == dict.fromkeys(quiz.PERFIS, 4)


def test_as_quatro_respostas_de_uma_pergunta_puxam_para_perfis_diferentes():
    for pergunta in quiz.PERGUNTAS:
        principais = [principal for _, principal, _ in pergunta["opcoes"]]
        assert len(set(principais)) == 4, pergunta["pergunta"]
        assert all(principal != secundario for _, principal, secundario in pergunta["opcoes"])
        assert len({texto for texto, _, _ in pergunta["opcoes"]}) == 4


def test_resultado_de_quem_marca_sempre_a_primeira():
    # contando à mão as dez primeiras respostas: raiz 5 (1+1+2+1), real 4 (1+1+2); os outros ficam com 3 ou 2
    resultado = quiz.resultado([0] * 10)

    assert resultado["perfil"] == "Raiz brasileira"
    assert resultado["descricao"] == quiz.PERFIS["raiz"]["descricao"]
    assert resultado["segundo"] == "Curiosidade em pessoa"
    assert resultado["generos"] == [
        "Literatura brasileira", "Clássicos brasileiros", "Contos e crônicas", "Poesia", "Cordel",
        "Biografia e memórias", "História",
    ]
    assert resultado["livros"] == [
        {"titulo": "Torto Arado", "autor": "Itamar Vieira Junior"},
        {"titulo": "Capitães da Areia", "autor": "Jorge Amado"},
        {"titulo": "Auto da Compadecida", "autor": "Ariano Suassuna"},
        {"titulo": "Eu Sou Malala", "autor": "Malala Yousafzai"},
    ]


def test_empate_fica_com_quem_foi_escolhido_de_frente_mais_vezes():
    # ideias: três respostas de 2 pontos (perguntas 3, 7 e 8) = 6
    # cobertor: duas de 2 pontos (1 e 4) e duas de 1 ponto (2 e 9) = 6, e pontuou por último
    resultado = quiz.resultado([3, 3, 2, 0, 1, 3, 0, 3, 2, 3])

    assert (resultado["perfil"], resultado["segundo"]) == ("Cabeça nas ideias", "Time cobertor")


def test_empate_que_continua_fica_com_quem_pontuou_por_ultimo():
    # aventura: 2 pontos nas perguntas 2, 4 e 8 = 6; real: 2 pontos nas perguntas 5, 6 e 9 = 6.
    # Pela ordem da lista ganharia aventura, que é o primeiro perfil; ganha real, que pontuou depois.
    resultado = quiz.resultado([3, 0, 2, 2, 3, 2, 3, 1, 1, 0])

    assert (resultado["perfil"], resultado["segundo"]) == ("Curiosidade em pessoa", "Explora-mundos")


def test_na_mesma_resposta_ganha_o_perfil_que_levou_os_dois_pontos():
    # cobertor e romance terminam com 5 pontos e duas respostas de frente cada um, e os dois pontuam
    # na última resposta ("Todo mundo bem, com bolo na mesa"): cobertor com 2 pontos, romance com 1.
    resultado = quiz.resultado([0, 3, 0, 0, 1, 2, 3, 1, 0, 2])

    assert (resultado["perfil"], resultado["segundo"]) == ("Time cobertor", "Coração de manteiga")


def test_a_ordem_dos_perfis_na_lista_nao_decide_nada(monkeypatch):
    sorteio = random.Random(7)
    amostra = [[sorteio.randrange(4) for _ in range(10)] for _ in range(2000)]
    antes = [quiz.resultado(respostas) for respostas in amostra]

    monkeypatch.setattr(quiz, "PERFIS", dict(reversed(list(quiz.PERFIS.items()))))

    assert [quiz.resultado(respostas) for respostas in amostra] == antes


def test_nenhum_perfil_sai_muito_mais_que_os_outros():
    # Respondendo ao acaso, cada um dos dez perfis deve sair perto de 10% das vezes.
    sorteio = random.Random(2026)
    saidas = collections.Counter(
        quiz.resultado([sorteio.randrange(4) for _ in range(10)])["perfil"] for _ in range(20000)
    )

    assert set(saidas) == set(TITULOS.values())
    assert all(0.07 <= vezes / 20000 <= 0.13 for vezes in saidas.values()), saidas


def test_todo_resultado_sugere_generos_que_existem_e_quatro_livros_diferentes():
    sorteio = random.Random(11)
    for _ in range(3000):
        resultado = quiz.resultado([sorteio.randrange(4) for _ in range(10)])

        assert resultado["segundo"] in TITULOS.values() and resultado["segundo"] != resultado["perfil"]
        assert 3 <= len(resultado["generos"]) <= 7  # até 5 do perfil e 2 do segundo colocado
        assert len(resultado["generos"]) == len(set(resultado["generos"]))
        assert set(resultado["generos"]) <= set(regras.GENEROS)
        titulos = [livro["titulo"] for livro in resultado["livros"]]
        assert len(titulos) == 4 and len(set(titulos)) == 4


def test_cada_perfil_indica_tres_livros_com_titulo_e_autor_e_nenhum_se_repete():
    todos = [livro for perfil in quiz.PERFIS.values() for livro in perfil["livros"]]

    assert all(len(perfil["livros"]) == 3 for perfil in quiz.PERFIS.values())
    assert all(titulo.strip() and autor.strip() for titulo, autor in todos)
    assert len({titulo for titulo, _ in todos}) == 30


@pytest.mark.parametrize("respostas", [[], [0, 1, 2], [0] * 9 + [4], [0] * 9 + [-1], [0] * 11])
def test_respostas_incompletas_ou_invalidas(respostas):
    with pytest.raises(ValueError):
        quiz.resultado(respostas)


@pytest.mark.parametrize(
    "texto, respostas",
    [
        ("", []), (None, []), ("021", [0, 2, 1]), ("02x1", [0, 2]), ("9", []), ("014", [0, 1]),
        ("0213300123", [0, 2, 1, 3, 3, 0, 0, 1, 2, 3]),
        ("02133001230", [0, 2, 1, 3, 3, 0, 0, 1, 2, 3]),  # sobra depois da décima resposta é ignorada
    ],
)
def test_respostas_guardadas_no_endereco(texto, respostas):
    assert quiz.respostas_do_texto(texto) == respostas
