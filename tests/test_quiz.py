"""O quiz que sugere gêneros para quem não sabe o que pedir."""
import itertools

import pytest

import quiz
import regras


def test_seis_perguntas_com_quatro_respostas():
    assert len(quiz.PERGUNTAS) == 6
    assert all(len(pergunta["opcoes"]) == 4 for pergunta in quiz.PERGUNTAS)


def test_resultado_de_quem_marca_sempre_a_primeira():
    # contando à mão: aventura 5 (perguntas 2, 4 e 6), romance 5 (3, 4 e 5); o empate fica com quem vem antes
    resultado = quiz.resultado([0, 0, 0, 0, 0, 0])

    assert resultado["perfil"] == "Explora-mundos"
    assert resultado["generos"] == [
        "Alta fantasia", "Fantasia urbana", "Romantasia", "Viagem no tempo",
        "Romance contemporâneo", "Comédia romântica",
    ]
    assert resultado["descricao"]


def test_todo_resultado_possivel_so_sugere_generos_que_existem():
    for respostas in itertools.product(range(4), repeat=6):
        generos = quiz.resultado(list(respostas))["generos"]
        assert 3 <= len(generos) <= 6
        assert len(generos) == len(set(generos))
        assert set(generos) <= set(regras.GENEROS)


def test_todos_os_perfis_podem_sair():
    perfis = {quiz.resultado(list(r))["perfil"] for r in itertools.product(range(4), repeat=6)}

    assert perfis == {perfil["titulo"] for perfil in quiz.PERFIS.values()}
    assert len(perfis) == 10


@pytest.mark.parametrize("respostas", [[], [0, 1, 2], [0, 0, 0, 0, 0, 4], [0, 0, 0, 0, 0, -1], [0] * 7])
def test_respostas_incompletas_ou_invalidas(respostas):
    with pytest.raises(ValueError):
        quiz.resultado(respostas)


@pytest.mark.parametrize(
    "texto, respostas",
    [("", []), (None, []), ("021", [0, 2, 1]), ("0213300", [0, 2, 1, 3, 3, 0]), ("02x1", [0, 2]), ("9", []), ("014", [0, 1])],
)
def test_respostas_guardadas_no_endereco(texto, respostas):
    assert quiz.respostas_do_texto(texto) == respostas
