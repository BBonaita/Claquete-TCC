"""Contas de usuário do Claquete, guardadas num arquivo JSON local.

A senha nunca é gravada: só um hash PBKDF2-SHA256 com sal aleatório.
Para o TCC, use apenas contas de teste com dados fictícios (LGPD).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from .dados import PASTA_DADOS

ARQUIVO_PADRAO = Path(os.environ.get("CLAQUETE_USUARIOS", PASTA_DADOS / "usuarios.json"))
ITERACOES = 200_000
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


class RepositorioUsuarios:
    def __init__(self, arquivo: Path = ARQUIVO_PADRAO):
        self.arquivo = Path(arquivo)

    # ----------------------------------------------------------- leitura/escrita
    def _ler(self) -> dict:
        if not self.arquivo.exists():
            return {}
        return json.loads(self.arquivo.read_text(encoding="utf-8"))

    def _gravar(self, dados: dict) -> None:
        self.arquivo.parent.mkdir(parents=True, exist_ok=True)
        temporario = self.arquivo.with_suffix(".tmp")
        temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
        temporario.replace(self.arquivo)

    # ----------------------------------------------------------- operações
    def cadastrar(self, nome: str, email: str, senha: str, **perfil) -> Usuario:
        nome, email = nome.strip(), email.strip().lower()
        if not nome:
            raise ErroCadastro("Informe seu nome ou apelido.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ErroCadastro("Informe um e-mail válido.")
        if len(senha) < 8:
            raise ErroCadastro("A senha precisa ter pelo menos 8 caracteres.")
        with _trava:
            dados = self._ler()
            if email in dados:
                raise ErroCadastro("Já existe uma conta com esse e-mail. Use a aba Entrar.")
            usuario = Usuario(email=email, nome=nome, criado_em=datetime.now().isoformat(timespec="seconds"), **perfil)
            sal = os.urandom(16)
            dados[email] = {"perfil": asdict(usuario), "sal": sal.hex(), "senha_hash": _hash_senha(senha, sal)}
            self._gravar(dados)
        return usuario

    def entrar(self, email: str, senha: str) -> Usuario:
        registro = self._ler().get(email.strip().lower())
        if registro is None:
            raise ErroCadastro("E-mail ou senha incorretos.")
        calculado = _hash_senha(senha, bytes.fromhex(registro["sal"]))
        if not hmac.compare_digest(calculado, registro["senha_hash"]):
            raise ErroCadastro("E-mail ou senha incorretos.")
        campos = Usuario.__dataclass_fields__
        return Usuario(**{k: v for k, v in registro["perfil"].items() if k in campos})

    def salvar(self, usuario: Usuario) -> None:
        with _trava:
            dados = self._ler()
            if usuario.email not in dados:
                raise ErroCadastro("Conta não encontrada.")
            dados[usuario.email]["perfil"] = asdict(usuario)
            self._gravar(dados)
