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
