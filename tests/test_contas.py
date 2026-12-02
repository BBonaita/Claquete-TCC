"""Contas: sessão do cookie, recuperação de senha e amigos."""

from datetime import datetime, timedelta

import pytest

from recomendador.usuarios import ErroCadastro, RepositorioUsuarios, mascarar_email


@pytest.fixture
def repo(tmp_path):
    r = RepositorioUsuarios(tmp_path / "usuarios.json")
    r.cadastrar("Ana", "ana@teste.com", "senha12345")
    r.cadastrar("Bia", "bia@teste.com", "senha12345")
    return r


def test_sessao_do_cookie(repo):
    token = repo.criar_sessao("ana@teste.com")
    assert repo.usuario_da_sessao(token).nome == "Ana"
    assert repo.usuario_da_sessao("token-falso") is None
    assert token not in repo.arquivo_sessoes.read_text()  # só o hash fica gravado
    repo.encerrar_sessao(token)
    assert repo.usuario_da_sessao(token) is None


def test_sessao_vencida_e_sair_de_todos(repo):
    vencido = repo.criar_sessao("ana@teste.com", dias=-1)
    assert repo.usuario_da_sessao(vencido) is None
    a, b = repo.criar_sessao("ana@teste.com"), repo.criar_sessao("ana@teste.com")
    repo.encerrar_sessoes("ana@teste.com", exceto=a)
    assert repo.usuario_da_sessao(a) and repo.usuario_da_sessao(b) is None


def test_recuperar_com_codigo_de_recuperacao(repo):
    codigo = repo.gerar_codigo_recuperacao("ana@teste.com")
    sessao = repo.criar_sessao("ana@teste.com")
    with pytest.raises(ErroCadastro):
        repo.redefinir_senha("ana@teste.com", "AAAA-BBBB-CCCC", "novaSenha123")
    novo = repo.redefinir_senha("ana@teste.com", codigo.lower().replace("-", " "), "novaSenha123")
    assert repo.entrar("ana@teste.com", "novaSenha123").nome == "Ana"
    with pytest.raises(ErroCadastro):
        repo.entrar("ana@teste.com", "senha12345")
    assert repo.usuario_da_sessao(sessao) is None  # trocar a senha desconecta os aparelhos
    with pytest.raises(ErroCadastro):  # o código antigo não vale mais
        repo.redefinir_senha("ana@teste.com", codigo, "outraSenha123")
    repo.redefinir_senha("ana@teste.com", novo, "outraSenha123")


def test_recuperar_com_codigo_por_email(repo):
    assert repo.pedir_codigo_email("ninguem@teste.com") is None
    codigo = repo.pedir_codigo_email("bia@teste.com")
    assert len(codigo) == 6 and codigo.isdigit()
    errado = "000000" if codigo != "000000" else "111111"
    for _ in range(5):
        with pytest.raises(ErroCadastro):
            repo.redefinir_senha("bia@teste.com", errado, "novaSenha123")
    with pytest.raises(ErroCadastro, match="venceu"):  # tentativas esgotadas
        repo.redefinir_senha("bia@teste.com", codigo, "novaSenha123")
    codigo = repo.pedir_codigo_email("bia@teste.com")
    repo.redefinir_senha("bia@teste.com", codigo, "novaSenha123")
    assert repo.entrar("bia@teste.com", "novaSenha123")
    # código vencido
    codigo = repo.pedir_codigo_email("bia@teste.com")
    dados = repo._ler()
    dados["bia@teste.com"]["codigo_email"]["expira"] = (datetime.now() - timedelta(minutes=1)).isoformat()
    repo._gravar(dados)
    with pytest.raises(ErroCadastro, match="venceu"):
        repo.redefinir_senha("bia@teste.com", codigo, "maisUmaSenha1")


def test_trocar_senha(repo):
    with pytest.raises(ErroCadastro):
        repo.trocar_senha("ana@teste.com", "errada123", "novaSenha123")
    repo.trocar_senha("ana@teste.com", "senha12345", "novaSenha123")
    assert repo.entrar("ana@teste.com", "novaSenha123")


def test_amigos(repo):
    ana, bia = repo.carregar("ana@teste.com"), repo.carregar("bia@teste.com")
    assert ana.codigo_amigo.startswith("CLQ-") and ana.codigo_amigo != bia.codigo_amigo
    assert repo.buscar(bia.codigo_amigo.lower().replace("clq-", ""), "ana@teste.com").email == "bia@teste.com"
    assert repo.buscar("BIA@teste.com", "ana@teste.com").nome == "Bia"
    assert repo.buscar("Bia", "ana@teste.com") is None  # não dá para listar contas pelo nome
    assert repo.buscar("ana@teste.com", "ana@teste.com") is None
    assert repo.pedir_amizade("ana@teste.com", "bia@teste.com") == "enviado"
    assert repo.carregar("bia@teste.com").pedidos_recebidos == ["ana@teste.com"]
    # salvar o perfil com dados antigos não apaga o pedido
    bia.nome = "Bia S."
    repo.salvar(bia)
    assert repo.carregar("bia@teste.com").pedidos_recebidos == ["ana@teste.com"]
    repo.responder_pedido("bia@teste.com", "ana@teste.com", aceitar=True)
    assert repo.carregar("ana@teste.com").amigos == ["bia@teste.com"]
    assert repo.carregar("bia@teste.com").amigos == ["ana@teste.com"]
    assert repo.carregar("ana@teste.com").pedidos_enviados == []
    assert repo.pedir_amizade("bia@teste.com", "ana@teste.com") == "ja_amigos"
    repo.desfazer_amizade("ana@teste.com", "bia@teste.com")
    assert repo.carregar("bia@teste.com").amigos == []
    # pedido cruzado vira amizade na hora
    repo.pedir_amizade("ana@teste.com", "bia@teste.com")
    assert repo.pedir_amizade("bia@teste.com", "ana@teste.com") == "amigos"
    assert mascarar_email("ana.souza@gmail.com") == "an***@gmail.com"


def test_envio_do_codigo_por_email(monkeypatch):
    from interface import email_envio

    enviados = []

    class SMTPFalso:
        def __init__(self, servidor, porta, context=None, timeout=None):
            self.servidor = servidor
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def login(self, usuario, senha):
            assert usuario == "app@exemplo.com" and senha == "segredo"
        def send_message(self, msg):
            enviados.append(msg)

    monkeypatch.setattr(email_envio, "_config", lambda: {"servidor": "smtp.exemplo.com", "porta": 465,
                                                          "usuario": "app@exemplo.com", "senha": "segredo"})
    monkeypatch.setattr(email_envio.smtplib, "SMTP_SSL", SMTPFalso)
    email_envio.enviar_codigo("ana@teste.com", "Ana", "123456", 15)
    assert enviados[0]["To"] == "ana@teste.com" and "123456" in enviados[0].get_content()
