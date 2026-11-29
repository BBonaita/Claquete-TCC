"""Conexões HTTPS usando os certificados do próprio sistema operacional.

No Windows, o Python às vezes não consegue confirmar o certificado de um site
(erro CERTIFICATE_VERIFY_FAILED), seja porque o site manda a cadeia de
certificados incompleta, seja porque um antivírus inspeciona as conexões.
O pacote `truststore` faz o Python confiar nos mesmos certificados que o
navegador, o que resolve esses casos sem desligar a verificação.
"""


def usar_certificados_do_sistema() -> None:
    try:
        import truststore
    except ImportError:  # sem o pacote, segue com os certificados padrão do Python
        return
    truststore.inject_into_ssl()
