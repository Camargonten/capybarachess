"""Cliente de teste que se comporta como o navegador da beta.

Captura o X-CSRF-Token devolvido pelo servidor (login/cadastro/Google e
respostas autenticadas) e o reenvia nas escritas seguintes. Sem isto, os
testes antigos receberiam 403 do csrf_guard, como um navegador sem o
wrapper de fetch da beta.
"""
from flask.testing import FlaskClient


class CsrfClient(FlaskClient):
    _csrf_token = None

    def open(self, *args, **kwargs):
        method = str(kwargs.get("method") or "GET").upper()
        # Beta 359 (QA): suites antigas cadastram sem data de nascimento
        # nem aceite versionado e recebiam 400 em cascata. Como o
        # navegador atual, completa SO os campos ausentes do cadastro;
        # quem quer provar recusa manda o campo errado de proposito
        # (presente, mesmo invalido, nao e tocado) ou usa
        # headers={'X-Test-Register-Raw': '1'} para enviar cru.
        path = str(args[0]) if args else str(kwargs.get("path") or "")
        headers_in = kwargs.get("headers") or {}
        raw = any(k.lower() == "x-test-register-raw" for k in headers_in)
        if method == "POST" and path.split("?")[0].endswith("/register") \
                and not raw and isinstance(kwargs.get("json"), dict):
            from core.config import PRIVACY_VERSION, TERMS_VERSION
            payload = dict(kwargs["json"])
            if "birthdate" not in payload \
                    and "birthdate_parts" not in payload:
                payload["birthdate_parts"] = \
                    {"day": 15, "month": 6, "year": 1990}
            payload.setdefault("terms_accepted", True)
            payload.setdefault("terms_version", TERMS_VERSION)
            payload.setdefault("privacy_accepted", True)
            payload.setdefault("privacy_version", PRIVACY_VERSION)
            kwargs["json"] = payload
        # client.post(...) passa method via kwargs; open(path, method=...) idem.
        if method not in {"GET", "HEAD", "OPTIONS"} and self._csrf_token:
            headers = dict(kwargs.get("headers") or {})
            if not any(k.lower() == "x-csrf-token" for k in headers):
                headers["X-CSRF-Token"] = self._csrf_token
                kwargs["headers"] = headers
        response = super().open(*args, **kwargs)
        token = response.headers.get("X-CSRF-Token")
        if token:
            self._csrf_token = token
        return response


def install(app):
    app.test_client_class = CsrfClient
    return app
