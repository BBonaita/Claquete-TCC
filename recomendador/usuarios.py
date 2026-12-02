"""Contas de usuário do Claquete, guardadas num arquivo JSON local.

A senha nunca é gravada: só um hash PBKDF2-SHA256 com sal aleatório. O mesmo vale para
os códigos de recuperação, os códigos enviados por e-mail e os tokens de sessão (cookies):
só o resumo (hash) fica no arquivo.
Para o TCC, use apenas contas de teste com dados fictícios (LGPD).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from .dados import PASTA_DADOS

ARQUIVO_PADRAO = Path(os.environ.get("CLAQUETE_USUARIOS", PASTA_DADOS / "usuarios.json"))
ITERACOES = 200_000
DIAS_SESSAO = 30  # por quanto tempo o "manter conectado" vale
MINUTOS_CODIGO_EMAIL = 15
TENTATIVAS_CODIGO = 5
_ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sem 0/O e 1/I, que se confundem
_trava = threading.Lock()

OPCOES_TIPO = ["Filmes", "Séries", "Ambos"]
OPCOES_AUDIO = ["Legendado", "Dublado", "Ambos"]
OPCOES_LOCAL = ["Em casa", "No cinema", "Ambos"]
OPCOES_IDIOMA = ["Português", "English", "Español"]
OPCOES_PAIS = ["Brasil", "Portugal", "Outro"]


class ErroCadastro(ValueError):
    """Dado inválido no cadastro ou no login (mensagem pronta para mostrar)."""


@dataclass
class Usuario:
    email: str
    nome: str
    cidade: str = ""
    pais: str = "Brasil"
    idioma: str = "Português"
    tipo: str = "Ambos"
    audio: str = "Legendado"
    local: str = "Ambos"
    tema: str = "noturno"
    generos: list[str] = field(default_factory=list)
    assistidos: list[int] = field(default_factory=list)  # filmes marcados como "assisti e gostei"
    notas: dict[str, float] = field(default_factory=dict)  # movieId (texto) -> nota de 0,5 a 5
    historico: list[dict] = field(default_factory=list)  # filmes que o grupo escolheu assistir
    grupos: list[dict] = field(default_factory=list)  # grupos salvos: {"nome", "membros": [{"nome", "avaliacoes"}]}
    pessoas: list[dict] = field(default_factory=list)  # pessoas salvas: {"nome", "avaliacoes": {movieId: nota}}
    codigo_amigo: str = ""  # código curto para outras pessoas acharem a conta (ex.: CLQ-7K2M9P)
    amigos: list[str] = field(default_factory=list)  # e-mails de quem aceitou a amizade
    pedidos_recebidos: list[str] = field(default_factory=list)
    pedidos_enviados: list[str] = field(default_factory=list)

    def pessoa_salva(self, nome: str) -> dict | None:
        alvo = nome.strip().lower()
        return next((p for p in self.pessoas if p["nome"].strip().lower() == alvo), None)

    def salvar_pessoa(self, nome: str, avaliacoes: dict) -> None:
        """Guarda (ou atualiza) as notas de alguém que costuma assistir com a pessoa."""
        registro = {"nome": nome.strip(), "avaliacoes": {str(m): float(n) for m, n in avaliacoes.items()}}
        self.pessoas = [p for p in self.pessoas if p["nome"].strip().lower() != nome.strip().lower()] + [registro]
    criado_em: str = ""

    def avaliacoes(self, nota_assistido: float = 4.5) -> dict[int, float]:
        """Notas para o modelo: as estrelas dadas e, para os marcados como assistidos, uma nota alta."""
        saida = {int(m): nota_assistido for m in self.assistidos}
        saida.update({int(m): float(n) for m, n in self.notas.items()})
        return saida


def _hash_senha(senha: str, sal: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), sal, ITERACOES).hex()


def _resumo(texto: str) -> str:
    """Hash rápido para tokens e códigos aleatórios (já têm entropia suficiente)."""
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _aleatorio(n: int) -> str:
    return "".join(secrets.choice(_ALFABETO) for _ in range(n))


def _limpar_codigo(codigo: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", codigo.upper())


def mascarar_email(email: str) -> str:
    """ana.souza@gmail.com -> an***@gmail.com (para mostrar a outras pessoas)."""
    nome, _, dominio = email.partition("@")
    return f"{nome[:2]}***@{dominio}"


def _validar_senha(senha: str) -> None:
    if len(senha) < 8:
        raise ErroCadastro("A senha precisa ter pelo menos 8 caracteres.")


class RepositorioUsuarios:
    def __init__(self, arquivo: Path = ARQUIVO_PADRAO):
        self.arquivo = Path(arquivo)
        self.arquivo_sessoes = self.arquivo.with_name(self.arquivo.stem + "_sessoes.json")

    # ----------------------------------------------------------- leitura/escrita
    @staticmethod
    def _ler_json(arquivo: Path) -> dict:
        if not arquivo.exists():
            return {}
        return json.loads(arquivo.read_text(encoding="utf-8"))

    @staticmethod
    def _gravar_json(arquivo: Path, dados: dict) -> None:
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        temporario = arquivo.with_suffix(".tmp")
        temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
        temporario.replace(arquivo)

    def _ler(self) -> dict:
        return self._ler_json(self.arquivo)

    def _gravar(self, dados: dict) -> None:
        self._gravar_json(self.arquivo, dados)

    @staticmethod
    def _perfil(registro: dict) -> Usuario:
        campos = Usuario.__dataclass_fields__
        return Usuario(**{k: v for k, v in registro["perfil"].items() if k in campos})

    @staticmethod
    def _novo_codigo_amigo(dados: dict) -> str:
        usados = {r["perfil"].get("codigo_amigo") for r in dados.values()}
        while True:
            codigo = "CLQ-" + _aleatorio(6)
            if codigo not in usados:
                return codigo

    def _garantir_codigo_amigo(self, dados: dict, email: str) -> bool:
        """Contas antigas não tinham código de amigo: cria na primeira vez que forem lidas."""
        perfil = dados[email]["perfil"]
        if perfil.get("codigo_amigo"):
            return False
        perfil["codigo_amigo"] = self._novo_codigo_amigo(dados)
        return True

    # ----------------------------------------------------------- cadastro e login
    def cadastrar(self, nome: str, email: str, senha: str, **perfil) -> Usuario:
        nome, email = nome.strip(), email.strip().lower()
        if not nome:
            raise ErroCadastro("Informe seu nome ou apelido.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ErroCadastro("Informe um e-mail válido.")
        _validar_senha(senha)
        with _trava:
            dados = self._ler()
            if email in dados:
                raise ErroCadastro("Já existe uma conta com esse e-mail. Use a aba Entrar.")
            usuario = Usuario(
                email=email, nome=nome, criado_em=datetime.now().isoformat(timespec="seconds"),
                codigo_amigo=self._novo_codigo_amigo(dados), **perfil,
            )
            sal = os.urandom(16)
            dados[email] = {"perfil": asdict(usuario), "sal": sal.hex(), "senha_hash": _hash_senha(senha, sal)}
            self._gravar(dados)
        return usuario

    def entrar(self, email: str, senha: str) -> Usuario:
        email = email.strip().lower()
        registro = self._ler().get(email)
        if registro is None:
            raise ErroCadastro("E-mail ou senha incorretos.")
        calculado = _hash_senha(senha, bytes.fromhex(registro["sal"]))
        if not hmac.compare_digest(calculado, registro["senha_hash"]):
            raise ErroCadastro("E-mail ou senha incorretos.")
        return self.carregar(email)

    def carregar(self, email: str) -> Usuario | None:
        """Perfil atualizado de uma conta (sem dados de senha)."""
        email = email.strip().lower()
        with _trava:
            dados = self._ler()
            if email not in dados:
                return None
            if self._garantir_codigo_amigo(dados, email):
                self._gravar(dados)
            return self._perfil(dados[email])

    def salvar(self, usuario: Usuario) -> None:
        with _trava:
            dados = self._ler()
            if usuario.email not in dados:
                raise ErroCadastro("Conta não encontrada.")
            perfil = asdict(usuario)
            # amizades são gravadas pelas operações próprias, que mexem nas duas contas
            atual = dados[usuario.email]["perfil"]
            for campo in ("amigos", "pedidos_recebidos", "pedidos_enviados", "codigo_amigo"):
                if campo in atual:
                    perfil[campo] = atual[campo]
            dados[usuario.email]["perfil"] = perfil
            self._gravar(dados)

    # ----------------------------------------------------------- senha
    def _definir_senha(self, registro: dict, nova: str) -> None:
        sal = os.urandom(16)
        registro["sal"], registro["senha_hash"] = sal.hex(), _hash_senha(nova, sal)
        registro.pop("codigo_email", None)

    def trocar_senha(self, email: str, atual: str, nova: str) -> None:
        self.entrar(email, atual)  # confere a senha atual
        _validar_senha(nova)
        with _trava:
            dados = self._ler()
            self._definir_senha(dados[email.strip().lower()], nova)
            self._gravar(dados)

    def gerar_codigo_recuperacao(self, email: str) -> str:
        """Código para trocar a senha sem e-mail. É mostrado uma vez só; aqui fica só o hash."""
        codigo = "-".join(_aleatorio(4) for _ in range(3))
        with _trava:
            dados = self._ler()
            dados[email.strip().lower()]["recuperacao_hash"] = _resumo(_limpar_codigo(codigo))
            self._gravar(dados)
        return codigo

    def pedir_codigo_email(self, email: str) -> str | None:
        """Cria um código de 6 dígitos (válido por 15 minutos) para mandar por e-mail.
        Devolve None se a conta não existir (a tela mostra a mesma mensagem nos dois casos)."""
        email = email.strip().lower()
        codigo = f"{secrets.randbelow(1_000_000):06d}"
        with _trava:
            dados = self._ler()
            if email not in dados:
                return None
            expira = datetime.now() + timedelta(minutes=MINUTOS_CODIGO_EMAIL)
            dados[email]["codigo_email"] = {"hash": _resumo(codigo), "expira": expira.isoformat(), "tentativas": 0}
            self._gravar(dados)
        return codigo

    def redefinir_senha(self, email: str, codigo: str, nova: str) -> str:
        """Troca a senha com o código do e-mail ou com o código de recuperação.
        Desconecta todos os aparelhos e devolve um código de recuperação novo."""
        email = email.strip().lower()
        _validar_senha(nova)
        limpo = _limpar_codigo(codigo)
        erro = ErroCadastro("Código inválido ou vencido. Confira e tente de novo.")
        with _trava:
            dados = self._ler()
            registro = dados.get(email)
            if registro is None or not limpo:
                raise erro
            valido = False
            pedido = registro.get("codigo_email")
            if pedido and len(limpo) == 6 and limpo.isdigit():
                if datetime.now() > datetime.fromisoformat(pedido["expira"]) or pedido["tentativas"] >= TENTATIVAS_CODIGO:
                    registro.pop("codigo_email", None)
                    self._gravar(dados)
                    raise ErroCadastro("Esse código venceu. Peça um código novo.")
                if hmac.compare_digest(_resumo(limpo), pedido["hash"]):
                    valido = True
                else:
                    pedido["tentativas"] += 1
                    self._gravar(dados)
            elif registro.get("recuperacao_hash") and hmac.compare_digest(_resumo(limpo), registro["recuperacao_hash"]):
                valido = True
            if not valido:
                raise erro
            self._definir_senha(registro, nova)
            novo = "-".join(_aleatorio(4) for _ in range(3))
            registro["recuperacao_hash"] = _resumo(_limpar_codigo(novo))
            self._gravar(dados)
        self.encerrar_sessoes(email)
        return novo

    # ----------------------------------------------------------- sessões (cookie "manter conectado")
    def criar_sessao(self, email: str, dias: int = DIAS_SESSAO) -> str:
        token = secrets.token_urlsafe(32)
        agora = datetime.now()
        with _trava:
            sessoes = {
                h: s for h, s in self._ler_json(self.arquivo_sessoes).items()
                if datetime.fromisoformat(s["expira"]) > agora
            }
            sessoes[_resumo(token)] = {"email": email.strip().lower(), "expira": (agora + timedelta(days=dias)).isoformat()}
            self._gravar_json(self.arquivo_sessoes, sessoes)
        return token

    def usuario_da_sessao(self, token: str | None) -> Usuario | None:
        if not token or not isinstance(token, str):
            return None
        sessao = self._ler_json(self.arquivo_sessoes).get(_resumo(token))
        if not sessao or datetime.fromisoformat(sessao["expira"]) <= datetime.now():
            return None
        return self.carregar(sessao["email"])

    def encerrar_sessao(self, token: str | None) -> None:
        if not token:
            return
        with _trava:
            sessoes = self._ler_json(self.arquivo_sessoes)
            if sessoes.pop(_resumo(token), None) is not None:
                self._gravar_json(self.arquivo_sessoes, sessoes)

    def encerrar_sessoes(self, email: str, exceto: str | None = None) -> None:
        """Desconecta a conta de todos os aparelhos (menos o atual, se `exceto` for o token dele)."""
        email = email.strip().lower()
        manter = _resumo(exceto) if exceto else None
        with _trava:
            sessoes = self._ler_json(self.arquivo_sessoes)
            restantes = {h: s for h, s in sessoes.items() if s["email"] != email or h == manter}
            self._gravar_json(self.arquivo_sessoes, restantes)

    # ----------------------------------------------------------- amigos
    def buscar(self, termo: str, quem_busca: str) -> Usuario | None:
        """Acha uma conta pelo e-mail exato ou pelo código de amigo (não lista contas por nome)."""
        termo = termo.strip()
        if not termo:
            return None
        dados = self._ler()
        if "@" in termo:
            email = termo.lower()
        else:
            alvo = _limpar_codigo(termo)
            alvo = alvo if alvo.startswith("CLQ") else "CLQ" + alvo
            email = next((e for e, r in dados.items() if _limpar_codigo(r["perfil"].get("codigo_amigo", "")) == alvo), None)
        if not email or email not in dados or email == quem_busca.strip().lower():
            return None
        return self.carregar(email)

    def _par(self, dados: dict, a: str, b: str) -> tuple[dict, dict]:
        if a not in dados or b not in dados:
            raise ErroCadastro("Conta não encontrada.")
        return dados[a]["perfil"], dados[b]["perfil"]

    def pedir_amizade(self, de: str, para: str) -> str:
        """Manda um pedido. Se a outra pessoa já tinha pedido, vira amizade na hora.
        Devolve "enviado", "amigos" ou "ja_amigos"."""
        de, para = de.strip().lower(), para.strip().lower()
        if de == para:
            raise ErroCadastro("Esse é o seu próprio perfil.")
        with _trava:
            dados = self._ler()
            p_de, p_para = self._par(dados, de, para)
            for p in (p_de, p_para):
                for campo in ("amigos", "pedidos_recebidos", "pedidos_enviados"):
                    p.setdefault(campo, [])
            if para in p_de["amigos"]:
                return "ja_amigos"
            if para in p_de["pedidos_recebidos"]:  # a outra pessoa já tinha pedido
                resultado = "amigos"
                self._aceitar(p_de, p_para, de, para)
            else:
                resultado = "enviado"
                if para not in p_de["pedidos_enviados"]:
                    p_de["pedidos_enviados"].append(para)
                if de not in p_para["pedidos_recebidos"]:
                    p_para["pedidos_recebidos"].append(de)
            self._gravar(dados)
        return resultado

    @staticmethod
    def _aceitar(p_eu: dict, p_outro: dict, eu: str, outro: str) -> None:
        p_eu["pedidos_recebidos"] = [e for e in p_eu["pedidos_recebidos"] if e != outro]
        p_outro["pedidos_enviados"] = [e for e in p_outro.get("pedidos_enviados", []) if e != eu]
        p_eu["pedidos_enviados"] = [e for e in p_eu.get("pedidos_enviados", []) if e != outro]
        p_outro["pedidos_recebidos"] = [e for e in p_outro.get("pedidos_recebidos", []) if e != eu]
        if outro not in p_eu["amigos"]:
            p_eu["amigos"].append(outro)
        if eu not in p_outro.setdefault("amigos", []):
            p_outro["amigos"].append(eu)

    def responder_pedido(self, eu: str, outro: str, aceitar: bool) -> None:
        eu, outro = eu.strip().lower(), outro.strip().lower()
        with _trava:
            dados = self._ler()
            p_eu, p_outro = self._par(dados, eu, outro)
            for p in (p_eu, p_outro):
                for campo in ("amigos", "pedidos_recebidos", "pedidos_enviados"):
                    p.setdefault(campo, [])
            if outro not in p_eu["pedidos_recebidos"]:
                return
            if aceitar:
                self._aceitar(p_eu, p_outro, eu, outro)
            else:
                p_eu["pedidos_recebidos"].remove(outro)
                p_outro["pedidos_enviados"] = [e for e in p_outro["pedidos_enviados"] if e != eu]
            self._gravar(dados)

    def cancelar_pedido(self, eu: str, outro: str) -> None:
        eu, outro = eu.strip().lower(), outro.strip().lower()
        with _trava:
            dados = self._ler()
            p_eu, p_outro = self._par(dados, eu, outro)
            p_eu["pedidos_enviados"] = [e for e in p_eu.get("pedidos_enviados", []) if e != outro]
            p_outro["pedidos_recebidos"] = [e for e in p_outro.get("pedidos_recebidos", []) if e != eu]
            self._gravar(dados)

    def desfazer_amizade(self, eu: str, outro: str) -> None:
        eu, outro = eu.strip().lower(), outro.strip().lower()
        with _trava:
            dados = self._ler()
            p_eu, p_outro = self._par(dados, eu, outro)
            p_eu["amigos"] = [e for e in p_eu.get("amigos", []) if e != outro]
            p_outro["amigos"] = [e for e in p_outro.get("amigos", []) if e != eu]
            self._gravar(dados)
