"""Teste do fluxo completo da interface, sem navegador (streamlit.testing)."""

import os
import tempfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

if not (RAIZ / "data" / "movielens" / "ratings.csv").exists() and not (RAIZ / "data" / "exemplo" / "ratings.csv").exists():
    pytest.skip("sem base de dados", allow_module_level=True)

os.environ["CLAQUETE_USUARIOS"] = str(Path(tempfile.mkdtemp()) / "usuarios.json")


def _sem_erros(at):
    assert not at.exception, [e.value for e in at.exception]


def test_fluxo_completo():
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=90).run()
    _sem_erros(at)
    assert at.session_state["tela"] == "cadastro"

    # cadastro -> gêneros -> assistidos -> grupo
    for campo, valor in zip(at.text_input, ["Teste", "teste@exemplo.com", "senha12345", "Divinópolis"]):
        campo.input(valor)
    at.checkbox[0].check()
    at.button(key="FormSubmitter:form_cadastro-Criar conta").click().run()
    _sem_erros(at)
    # o código de recuperação aparece uma vez, logo depois do cadastro
    assert at.session_state["tela"] == "codigo_recuperacao"
    codigo = at.session_state["codigo_recuperacao_novo"]
    assert codigo in [c.value for c in at.code]
    assert at.session_state["token_sessao"]  # "manter conectado"
    at.button(key="codigo_guardado").click().run()
    _sem_erros(at)
    assert at.session_state["tela"] == "generos"
    at.button(key="btn_genero_7").click().run()  # Drama
    at.button(key="btn_genero_6").click().run()  # Dorama
    assert at.session_state["generos_rascunho"] == ["Drama", "Dorama"]
    at.button(key="salvar_generos").click().run()
    assert at.session_state["tela"] == "assistidos"
    assert at.session_state["usuario"].generos == ["Dorama", "Drama"]
    [b for b in at.button if b.key and b.key.startswith("assisti_")][0].click().run()
    at.button(key="salvar_assistidos").click().run()
    _sem_erros(at)
    assert at.session_state["tela"] == "grupo"

    # os filmes marcados no cadastro aparecem na tela de avaliar da própria pessoa
    marcados = list(at.session_state["usuario"].assistidos)
    at.button(key="avaliar_0").click().run()
    _sem_erros(at)
    textos = " ".join(m.value for m in at.markdown)
    from recomendador.dados import carregar_base_padrao
    base = carregar_base_padrao()
    assert all(str(base.filmes.loc[f, "titulo"]) in textos for f in marcados)
    [b for b in at.button if b.key and b.key.startswith("pronto_")][0].click().run()
    assert at.session_state["usuario"].assistidos == marcados

    # grupo com convidado avaliado por um perfil de exemplo
    at.text_input[0].input("Lucas")
    at.button(key="FormSubmitter:form_pessoa-+ Adicionar").click().run()
    at.button(key="avaliar_1").click().run()
    at.button(key="exemplo_1").click().run()
    [b for b in at.button if b.key and b.key.startswith("pronto_")][0].click().run()
    _sem_erros(at)
    assert len(at.session_state["convidados"][0]["avaliacoes"]) == 10

    # buscar e adicionar mais um filme depois de já ter vários na lista
    at.button(key="avaliar_1").click().run()
    [t for t in at.text_input if t.label == "Buscar filme para adicionar"][0].input("exemplo").run()
    [b for b in at.button if b.key and "_add_" in b.key][0].click().run()
    [b for b in at.button if b.key and b.key.startswith("pronto_")][0].click().run()
    _sem_erros(at)
    assert len(at.session_state["convidados"][0]["avaliacoes"]) == 11

    # streamings -> estratégia -> resultado -> detalhes
    at.button_group[0].set_value(at.button_group[0].options[:3]).run()
    at.button(key="ir_estrategia").click().run()
    at.button(key="ir_resultado").click().run()
    _sem_erros(at)
    assert at.session_state["tela"] == "resultado" and at.session_state["previsoes"]
    # votação de verdade entre as opções
    at.button(key="ir_votacao").click().run()
    _sem_erros(at)
    assert at.session_state["tela"] == "votacao"
    opcoes = at.session_state["params"]["opcoes"]
    for grupo in at.button_group:  # todos votam na segunda opção
        grupo.set_value(opcoes[1]).run()
    at.button(key="apurar").click().run()
    _sem_erros(at)
    [b for b in at.button if b.key and b.key.startswith("escolher_votacao_")][0].click().run()
    assert at.session_state["usuario"].historico[0]["movie_id"] == opcoes[1]
    at.session_state["usuario"].historico.clear()

    # empate: cada um vota num filme diferente -> o app pede o desempate em vez de escolher sozinho
    for n, grupo in enumerate(at.button_group):
        grupo.set_value(opcoes[n]).run()
    at.button(key="apurar").click().run()
    _sem_erros(at)
    assert not [b for b in at.button if b.key and b.key.startswith("escolher_votacao_")]
    at.button(key="nova_rodada_outros").click().run()
    _sem_erros(at)
    assert not set(at.session_state["params"]["opcoes"]) & set(opcoes)  # filmes novos, nenhum repetido
    at.button(key="voltar_votacao").click().run()
    at.button(key="ir_votacao").click().run()
    opcoes = at.session_state["params"]["opcoes"]
    for n, grupo in enumerate(at.button_group):
        grupo.set_value(opcoes[n]).run()
    at.button(key="apurar").click().run()
    at.button(key="nova_rodada").click().run()
    assert at.session_state["params"]["opcoes"] == opcoes[:2]  # só os empatados
    for grupo in at.button_group:
        grupo.set_value(opcoes[0]).run()
    at.button(key="apurar").click().run()
    assert [b for b in at.button if b.key and b.key.startswith("escolher_votacao_")]
    at.button(key="voltar_votacao").click().run()

    [b for b in at.button if b.key and b.key.startswith("detalhes_")][0].click().run()
    _sem_erros(at)
    assert at.session_state["tela"] == "detalhes"

    # escolher o filme guarda no histórico; o grupo também pode ser salvo
    [b for b in at.button if b.key and b.key.startswith("escolher_detalhes_")][0].click().run()
    _sem_erros(at)
    assert len(at.session_state["usuario"].historico) == 1
    at.button(key="menu_detalhes").click().run()
    at.button(key="nav_historico").click().run()
    _sem_erros(at)
    assert at.session_state["tela"] == "historico"
    at.button(key="hist_assisti_0").click().run()
    [g for g in at.button_group if g.key == "hist_nota_0_1"][0].set_value(2).run()  # Lucas deu 2 estrelas
    at.button(key="hist_salvar_0").click().run()
    _sem_erros(at)
    u = at.session_state["usuario"]
    filme = u.historico[0]["movie_id"]
    assert filme in u.assistidos and u.notas[str(filme)] == 4.0
    assert u.pessoa_salva("Lucas")["avaliacoes"][str(filme)] == 2.0  # contou também para o contato salvo
    at.button(key="voltar_historico").click().run()
    assert at.session_state["tela"] == "detalhes"  # o Voltar leva para a tela de antes do menu

    at.button(key="menu_detalhes").click().run()
    at.button(key="nav_inicio").click().run()
    [t for t in at.text_input if t.label == "Nome do grupo"][0].input("Amigos")
    at.button(key="FormSubmitter:form_salvar_grupo-Salvar grupo").click().run()
    _sem_erros(at)
    assert at.session_state["usuario"].grupos[0]["nome"] == "Amigos"
    at.session_state["convidados"] = []
    at.run()
    # a pessoa salva volta com as notas que já tinha dado
    salvas = [g for g in at.button_group if g.key and g.key.startswith("w_pessoas_salvas")]
    salvas[0].set_value("Lucas").run()
    _sem_erros(at)
    assert at.session_state["convidados"][0]["nome"] == "Lucas"
    assert len(at.session_state["convidados"][0]["avaliacoes"]) == 12  # 11 notas + o filme do histórico
    at.session_state["convidados"] = []
    at.button(key="menu_grupo").click().run()
    at.button(key="nav_grupos").click().run()
    at.button(key="grupo_usar_0").click().run()
    _sem_erros(at)
    assert at.session_state["convidados"][0]["nome"] == "Lucas" and at.session_state["tela"] == "grupo"
    at.button(key="ir_estrategia").click().run()
    at.button(key="ir_resultado").click().run()
    [b for b in at.button if b.key and b.key.startswith("detalhes_")][0].click().run()

    # estratégia Maioria com votação feita pelo grupo vai direto para a votação
    at.button(key="voltar_detalhes").click().run()
    at.button(key="voltar_resultado").click().run()
    assert at.session_state["tela"] == "estrategia"
    [g for g in at.button_group if g.key == "w_estrategia"][0].set_value("maioria").run()
    [g for g in at.button_group if g.key == "w_modo_votacao"][0].set_value("O grupo vota").run()
    at.button(key="ir_votacao_direto").click().run()
    _sem_erros(at)
    assert at.session_state["tela"] == "votacao" and len(at.session_state["params"]["opcoes"]) >= 2
    at.button(key="voltar_votacao").click().run()
    [g for g in at.button_group if g.key == "w_modo_votacao"][0].set_value("Simulada pelo app").run()
    at.button(key="ir_resultado").click().run()
    [b for b in at.button if b.key and b.key.startswith("detalhes_")][0].click().run()

    # menu -> configurações -> modo dia -> sair
    at.button(key="menu_detalhes").click().run()
    at.button(key="nav_config").click().run()
    assert at.session_state["tela"] == "configuracoes"
    at.button(key="menu_configuracoes").click().run()  # abrir o menu de novo dentro das Configurações
    at.button(key="nav_config").click().run()
    at.button(key="voltar_configuracoes").click().run()
    assert at.session_state["tela"] == "detalhes"  # Voltar não fica preso nas Configurações
    at.button(key="menu_detalhes").click().run()
    at.button(key="nav_config").click().run()
    at.button_group[0].set_value("dia").run()
    assert at.session_state["tema"] == "noturno"  # só muda depois de salvar
    at.button(key="cfg_salvar").click().run()
    _sem_erros(at)
    assert at.session_state["tema"] == "dia" and at.session_state["usuario"].tema == "dia"
    at.button(key="cfg_sair").click().run()
    assert at.session_state["usuario"] is None


def _repo():
    from recomendador.usuarios import RepositorioUsuarios
    return RepositorioUsuarios(Path(os.environ["CLAQUETE_USUARIOS"]))


def test_esqueci_a_senha_com_codigo_de_recuperacao():
    repo = _repo()
    repo.cadastrar("Rita", "rita@exemplo.com", "senhaAntiga1")
    codigo = repo.gerar_codigo_recuperacao("rita@exemplo.com")
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=90).run()
    [g for g in at.button_group if g.key == "aba_acesso"][0].set_value("Entrar").run()
    at.button(key="esqueci").click().run()
    _sem_erros(at)
    assert at.session_state["tela"] == "recuperar"
    at.text_input(key="rec_email").input("rita@exemplo.com")
    campos = [t for t in at.text_input if t.key != "rec_email"]
    campos[0].input("XXXX-YYYY-ZZZZ"); campos[1].input("senhaNova123"); campos[2].input("senhaNova123")
    at.button(key="FormSubmitter:form_recuperar-Criar senha nova").click().run()
    assert at.session_state["usuario"] is None and at.error  # código errado
    campos = [t for t in at.text_input if t.key != "rec_email"]
    campos[0].input(codigo); campos[1].input("senhaNova123"); campos[2].input("senhaNova123")
    at.button(key="FormSubmitter:form_recuperar-Criar senha nova").click().run()
    _sem_erros(at)
    assert at.session_state["tela"] == "codigo_recuperacao" and at.session_state["usuario"].email == "rita@exemplo.com"
    assert repo.entrar("rita@exemplo.com", "senhaNova123")
    at.button(key="codigo_guardado").click().run()
    assert at.session_state["tela"] == "grupo"


def test_amigos_entram_no_grupo_com_as_notas_da_conta():
    repo = _repo()
    repo.cadastrar("Carol", "carol@exemplo.com", "senha12345")
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=90).run()
    at.button(key="demo").click().run()
    _sem_erros(at)
    token = at.session_state["token_sessao"]
    assert repo.usuario_da_sessao(token).email == "demo@claquete.app"

    # os amigos da conta de demonstração aparecem no grupo e entram com as notas deles
    [g for g in at.button_group if g.key == "w_amigos_0"][0].set_value("Lucas").run()
    _sem_erros(at)
    lucas = at.session_state["convidados"][0]
    assert lucas["conta"] == "lucas@demo.claquete.app" and len(lucas["avaliacoes"]) > 5
    assert not [b for b in at.button if b.key == "avaliar_1"]  # não dá para editar as notas de outra conta

    # achar a Carol pelo e-mail e mandar um pedido; ela aceita
    at.button(key="grupo_achar_amigos").click().run()
    _sem_erros(at)
    assert at.session_state["tela"] == "amigos"
    at.text_input[0].input("carol@exemplo.com")
    at.button(key="FormSubmitter:form_achar_amigo-Procurar").click().run()
    at.button(key="achado_pedir").click().run()
    _sem_erros(at)
    assert "demo@claquete.app" in repo.carregar("carol@exemplo.com").pedidos_recebidos
    repo.responder_pedido("carol@exemplo.com", "demo@claquete.app", aceitar=True)
    at.button(key="voltar_amigos").click().run()
    _sem_erros(at)
    [g for g in at.button_group if g.key == "w_amigos_1"][0].set_value("Carol").run()
    assert [c["nome"] for c in at.session_state["convidados"]] == ["Lucas", "Carol"]
    at.button(key="ir_estrategia").click().run()
    at.button(key="ir_resultado").click().run()
    _sem_erros(at)

    # sair desconecta o cookie deste aparelho
    at.button(key="menu_resultado").click().run()
    at.button(key="nav_sair").click().run()
    assert at.session_state["usuario"] is None and repo.usuario_da_sessao(token) is None
