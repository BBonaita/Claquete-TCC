"""Envio do código de recuperação de senha por e-mail (SMTP).

Configuração (opcional) em `.streamlit/secrets.toml` ou em Settings → Secrets no Streamlit Cloud:

    [email]
    servidor = "smtp.gmail.com"
    porta = 465
    usuario = "seuapp@gmail.com"
    senha = "senha de app de 16 letras"
    remetente = "Claquete <seuapp@gmail.com>"

Sem essa configuração, a recuperação continua funcionando com o código de recuperação
que a pessoa recebe ao criar a conta.
"""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

import streamlit as st


def _config() -> dict | None:
    try:
        cfg = dict(st.secrets["email"])
    except Exception:  # sem secrets.toml ou sem a seção [email]
        return None
    if not all(cfg.get(c) for c in ("servidor", "usuario", "senha")):
        return None
    return cfg


def email_configurado() -> bool:
    return _config() is not None


def enviar_codigo(destino: str, nome: str, codigo: str, minutos: int) -> None:
    """Manda o código de 6 dígitos. Levanta exceção se o servidor recusar."""
    cfg = _config()
    if cfg is None:
        raise RuntimeError("Envio de e-mail não configurado.")
    msg = EmailMessage()
    msg["Subject"] = f"Claquete: seu código é {codigo}"
    msg["From"] = cfg.get("remetente") or cfg["usuario"]
    msg["To"] = destino
    msg.set_content(
        f"Olá, {nome}!\n\n"
        f"Seu código para criar uma senha nova no Claquete é: {codigo}\n\n"
        f"Ele vale por {minutos} minutos. Se não foi você que pediu, pode ignorar este e-mail: "
        "sua senha continua a mesma.\n\n— Claquete"
    )
    porta = int(cfg.get("porta", 465))
    contexto = ssl.create_default_context()
    if porta == 465:
        with smtplib.SMTP_SSL(cfg["servidor"], porta, context=contexto, timeout=20) as smtp:
            smtp.login(cfg["usuario"], cfg["senha"])
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(cfg["servidor"], porta, timeout=20) as smtp:
            smtp.starttls(context=contexto)
            smtp.login(cfg["usuario"], cfg["senha"])
            smtp.send_message(msg)
