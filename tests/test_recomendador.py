"""Testes automatizados. Rode com:  python -m pytest -q"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from recomendador.agregacao import agregar  # noqa: E402
from recomendador.avaliacao import dividir_treino_teste, ndcg_at_k, precisao_at_k  # noqa: E402
from recomendador.dados import Base, padronizar_provedor  # noqa: E402
from recomendador.grupo import recomendar_para_grupo  # noqa: E402
from recomendador.modelo import ModeloFatoracao  # noqa: E402

# Matriz de exemplo: 3 membros × 4 filmes
NOTAS = np.array(
    [
        [5.0, 4.0, 1.0, 3.0],
        [5.0, 4.0, 5.0, 3.0],
        [1.0, 4.0, 5.0, 3.0],
    ]
)


# ---------------------------------------------------------------- agregação
def test_media_escolhe_maior_media():
    # médias: 3.67, 4.0, 3.67, 3.0  -> filme 1 primeiro
    assert agregar(NOTAS, "media", 1).tolist() == [1]


def test_menor_infelicidade_evita_nota_baixa():
    # mínimos: 1, 4, 1, 3 -> filme 1, depois filme 3
    assert agregar(NOTAS, "menor_infelicidade", 2).tolist() == [1, 3]


def test_maioria_conta_votos():
    # rodada 1: votos nos favoritos -> filme 0 (membros 0 e 1) vence com 2 votos
    assert agregar(NOTAS, "maioria", 1).tolist() == [0]


def test_maioria_nao_repete_filme():
    lista = agregar(NOTAS, "maioria", 4).tolist()
    assert sorted(lista) == [0, 1, 2, 3]


@pytest.mark.parametrize("estrategia", ["media", "menor_infelicidade", "maioria"])
def test_lista_vazia_e_k_maior_que_candidatos(estrategia):
    assert agregar(np.empty((2, 0)), estrategia, 5).tolist() == []
    assert len(agregar(NOTAS, estrategia, 10)) == 4


# ---------------------------------------------------------------- métricas
def test_precisao():
    assert precisao_at_k([1, 2, 3, 4, 5], {2, 4, 9}, 5) == pytest.approx(0.4)


def test_ndcg_perfeito_e_zero():
    assert ndcg_at_k([1, 2, 3], {1, 2}, 3) == pytest.approx(1.0)
    assert ndcg_at_k([7, 8, 9], {1, 2}, 3) == 0.0


def test_divisao_treino_teste_por_usuario():
    df = pd.DataFrame({"userId": [1] * 10 + [2] * 10, "movieId": range(20), "rating": 4.0})
    treino, teste = dividir_treino_teste(df, 0.2, semente=1)
    assert len(treino) + len(teste) == 20
    assert teste.groupby("userId").size().tolist() == [2, 2]


# ---------------------------------------------------------------- dados
def test_padronizar_provedor():
    assert padronizar_provedor("Netflix Standard with Ads") == "Netflix"
    assert padronizar_provedor("Amazon Prime Video with Ads") == "Prime Video"
    assert padronizar_provedor("Disney Plus") == "Disney+"
    assert padronizar_provedor("HBO Max") == "Max"
    assert padronizar_provedor("Serviço Desconhecido") == "Serviço Desconhecido"


# ---------------------------------------------------------------- modelo e grupo
@pytest.fixture(scope="module")
def cenario():
    rng = np.random.default_rng(0)
    linhas = [(u, m, float(rng.integers(1, 6))) for u in range(1, 31) for m in rng.choice(range(1, 41), 15, replace=False)]
    avaliacoes = pd.DataFrame(linhas, columns=["userId", "movieId", "rating"])
    filmes = pd.DataFrame({"titulo": [f"F{m}" for m in range(1, 41)]}, index=pd.Index(range(1, 41), name="movieId"))
    disponibilidade = {m: frozenset({"Netflix"}) for m in range(1, 21)}  # só 1–20 na Netflix
    base = Base(avaliacoes=avaliacoes, filmes=filmes, disponibilidade=disponibilidade, provedores=["Netflix"])
    modelo = ModeloFatoracao(n_fatores=4, n_iter=5).treinar(avaliacoes)
    return base, modelo


def test_modelo_preve_no_intervalo(cenario):
    _, modelo = cenario
    notas = modelo.prever_usuario(1)
    assert notas.min() >= 0.5 and notas.max() <= 5.0


def test_pessoa_nova_que_ama_um_filme(cenario):
    _, modelo = cenario
    sem_info = modelo.prever_pessoa_nova({})
    assert np.allclose(sem_info, np.clip(modelo.media + modelo.vies_item, 0.5, 5))
    com_info = modelo.prever_pessoa_nova({1: 5.0, 2: 5.0})
    assert com_info.shape == sem_info.shape


def test_restricao_so_recomenda_o_que_o_grupo_assina(cenario):
    base, modelo = cenario
    notas = [modelo.prever_usuario(1), modelo.prever_usuario(2)]
    recs = recomendar_para_grupo(modelo, base, notas, set(), "media", k=5, assinaturas={"Netflix"})
    assert recs and all(r.movie_id <= 20 for r in recs)
    assert all("Netflix" in r.streamings_do_grupo for r in recs)


def test_nao_recomenda_filme_ja_visto(cenario):
    base, modelo = cenario
    vistos = set(range(1, 36))
    recs = recomendar_para_grupo(modelo, base, [modelo.prever_usuario(1)], vistos, "maioria", k=10)
    assert {r.movie_id for r in recs} <= set(range(36, 41))


def test_assinatura_sem_filmes_devolve_lista_vazia(cenario):
    base, modelo = cenario
    recs = recomendar_para_grupo(modelo, base, [modelo.prever_usuario(1)], set(), "media", k=5, assinaturas={"Max"})
    assert recs == []


# ---------------------------------------------------------------- contas de usuário
from recomendador.usuarios import ErroCadastro, RepositorioUsuarios  # noqa: E402


def test_cadastro_e_login(tmp_path):
    repo = RepositorioUsuarios(tmp_path / "usuarios.json")
    u = repo.cadastrar("Bia", "Bia@Email.com", "senha-segura", cidade="Divinópolis")
    assert u.email == "bia@email.com"
    assert repo.entrar("bia@email.com", "senha-segura").cidade == "Divinópolis"
    texto = (tmp_path / "usuarios.json").read_text(encoding="utf-8")
    assert "senha-segura" not in texto  # a senha nunca é gravada


def test_login_com_senha_errada_e_email_repetido(tmp_path):
    repo = RepositorioUsuarios(tmp_path / "usuarios.json")
    repo.cadastrar("Bia", "bia@email.com", "senha-segura")
    with pytest.raises(ErroCadastro):
        repo.entrar("bia@email.com", "outra-senha")
    with pytest.raises(ErroCadastro):
        repo.cadastrar("Bia 2", "bia@email.com", "senha-segura")
    with pytest.raises(ErroCadastro):
        repo.cadastrar("Curta", "curta@email.com", "123")


def test_perfil_salvo_e_avaliacoes(tmp_path):
    repo = RepositorioUsuarios(tmp_path / "usuarios.json")
    u = repo.cadastrar("Bia", "bia@email.com", "senha-segura")
    u.assistidos = [1, 2]
    u.notas = {"2": 3.0, "3": 5.0}
    u.tema = "dia"
    repo.salvar(u)
    lido = repo.entrar("bia@email.com", "senha-segura")
    assert lido.tema == "dia"
    assert lido.avaliacoes() == {1: 4.5, 2: 3.0, 3: 5.0}  # a nota com estrelas vale mais que o "assisti"


# ---------------------------------------------------------------- gêneros favoritos
from recomendador.preferencias import aplicar_bonus_generos, mascara_generos  # noqa: E402


def test_bonus_de_genero(cenario):
    base, modelo = cenario
    base.filmes["generos"] = ["Drama" if m % 2 else "Comedy" for m in base.filmes.index]
    mascara = mascara_generos(modelo, base, ["Drama", "Dorama"])
    assert all(mascara == np.array([m % 2 == 1 for m in modelo.itens]))
    notas = np.full(len(modelo.itens), 3.0)
    com_bonus = aplicar_bonus_generos(notas, modelo, base, ["Drama"], bonus=0.5)
    assert np.allclose(com_bonus[mascara], 3.5) and np.allclose(com_bonus[~mascara], 3.0)
    assert np.array_equal(aplicar_bonus_generos(notas, modelo, base, ["Dorama"]), notas)  # dorama não existe na MovieLens


# ---------------------------------------------------------------- coleta do TMDB
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("coletar_tmdb", Path(__file__).resolve().parent.parent / "scripts" / "coletar_tmdb.py")
coletar_tmdb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(coletar_tmdb)


def test_classificacao_e_trailer():
    dados = {
        "release_dates": {"results": [
            {"iso_3166_1": "US", "release_dates": [{"certification": "R"}]},
            {"iso_3166_1": "BR", "release_dates": [{"certification": ""}, {"certification": "16"}]},
        ]},
        "videos": {"results": [
            {"site": "YouTube", "type": "Teaser", "key": "teaser", "iso_639_1": "pt"},
            {"site": "YouTube", "type": "Trailer", "key": "en", "iso_639_1": "en", "official": True},
            {"site": "YouTube", "type": "Trailer", "key": "pt", "iso_639_1": "pt"},
        ]},
    }
    assert coletar_tmdb._classificacao_br(dados) == "16"
    assert coletar_tmdb._trailer(dados) == "pt"
    assert coletar_tmdb._classificacao_br({}) is None and coletar_tmdb._trailer({}) is None
