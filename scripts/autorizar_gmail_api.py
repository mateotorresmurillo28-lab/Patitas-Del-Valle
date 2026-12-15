"""Obtiene un refresh token Gmail API con OAuth local y sin dependencias externas."""

import argparse
import json
import secrets
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

SCOPE = "https://www.googleapis.com/auth/gmail.send"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"


def intercambiar_codigo(client_id, client_secret, redirect_uri, codigo):
    solicitud = Request(
        TOKEN_URL,
        data=urlencode({
            "client_id": client_id,
            "client_secret": client_secret,
            "code": codigo,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }).encode("ascii"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urlopen(solicitud, timeout=20) as respuesta:
            resultado = json.loads(respuesta.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        raise RuntimeError("Google no pudo completar la autorización OAuth.") from error
    refresh_token = resultado.get("refresh_token")
    if not refresh_token:
        raise RuntimeError(
            "Google no devolvió refresh_token. Revoca el acceso previo de la app en tu cuenta Google y vuelve a autorizarla."
        )
    return refresh_token


def main():
    parser = argparse.ArgumentParser(
        description="Autoriza Gmail API para enviar enlaces de activación desde Patitas del Valle."
    )
    parser.add_argument("archivo_cliente_oauth", type=Path, help="JSON de credenciales OAuth de tipo Desktop app")
    args = parser.parse_args()

    try:
        credenciales = json.loads(args.archivo_cliente_oauth.read_text(encoding="utf-8"))
        app = credenciales.get("installed") or credenciales.get("web") or {}
        client_id = app["client_id"]
        client_secret = app["client_secret"]
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as error:
        raise SystemExit("No pude leer client_id y client_secret del JSON OAuth indicado.") from error

    estado = secrets.token_urlsafe(32)

    class Manejador(BaseHTTPRequestHandler):
        codigo = None
        error_oauth = None

        def do_GET(self):
            parametros = parse_qs(urlparse(self.path).query)
            if parametros.get("state", [None])[0] != estado:
                self.send_error(400, "Estado OAuth no válido")
                return
            self.__class__.error_oauth = parametros.get("error", [None])[0]
            self.__class__.codigo = parametros.get("code", [None])[0]
            cuerpo = "Autorización recibida. Puedes cerrar esta ventana y volver a la terminal."
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(cuerpo.encode("utf-8"))

        def log_message(self, *_args):
            return

    servidor = HTTPServer(("127.0.0.1", 0), Manejador)
    servidor.timeout = 1
    redirect_uri = f"http://127.0.0.1:{servidor.server_port}/oauth2callback"
    parametros = urlencode({
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": SCOPE,
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": estado,
    })
    print("Se abrirá Google para autorizar únicamente el envío de correo.")
    url_autorizacion = f"{AUTH_URL}?{parametros}"
    print(url_autorizacion)
    webbrowser.open(url_autorizacion)

    limite = time.monotonic() + 300
    try:
        while Manejador.codigo is None and Manejador.error_oauth is None and time.monotonic() < limite:
            servidor.handle_request()
    finally:
        servidor.server_close()

    if Manejador.error_oauth:
        raise SystemExit(f"Google canceló o rechazó la autorización: {Manejador.error_oauth}")
    if not Manejador.codigo:
        raise SystemExit("La autorización venció; ejecuta el script otra vez.")

    refresh_token = intercambiar_codigo(client_id, client_secret, redirect_uri, Manejador.codigo)
    print("\nCopia el valor siguiente directamente a GMAIL_API_REFRESH_TOKEN en Render:")
    print(refresh_token)
    print("\nNo lo publiques ni lo envíes por chat. Esta terminal es el único lugar donde se muestra.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Autorización cancelada.")
