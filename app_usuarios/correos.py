import base64
import json
import logging
from email.message import EmailMessage
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

logger = logging.getLogger(__name__)


class ErrorEnvioActivacion(Exception):
    """El correo de activación no pudo enviarse mediante Gmail API."""


def _solicitar_json(solicitud):
    try:
        with urlopen(solicitud, timeout=20) as respuesta:
            contenido = respuesta.read().decode("utf-8")
    except HTTPError as error:
        detalle = error.read().decode("utf-8", errors="replace")
        try:
            datos = json.loads(detalle)
        except json.JSONDecodeError:
            datos = {}
        if not isinstance(datos, dict):
            datos = {}
        error_api = datos.get("error")
        if isinstance(error_api, dict):
            mensaje = error_api.get("message") or error_api.get("status")
        else:
            mensaje = error_api or datos.get("error_description")
        logger.warning("Gmail API rechazó la solicitud (HTTP %s): %s", error.code, mensaje or "sin detalle")
        raise ErrorEnvioActivacion(
            f"Gmail API devolvió HTTP {error.code}: {mensaje or 'solicitud rechazada'}"
        ) from error
    except (URLError, TimeoutError, OSError) as error:
        logger.warning("No se pudo conectar con Google por HTTPS: %s", type(error).__name__)
        raise ErrorEnvioActivacion("No se pudo conectar con Google por HTTPS.") from error
    try:
        resultado = json.loads(contenido)
    except json.JSONDecodeError as error:
        raise ErrorEnvioActivacion("Google devolvió una respuesta no válida.") from error
    if not isinstance(resultado, dict):
        raise ErrorEnvioActivacion("Google devolvió una respuesta no válida.")
    return resultado


def _enviar_con_gmail_api(destinatario, asunto, cuerpo):
    credenciales = (
        settings.GMAIL_EMAIL,
        settings.GMAIL_API_CLIENT_ID,
        settings.GMAIL_API_CLIENT_SECRET,
        settings.GMAIL_API_REFRESH_TOKEN,
    )
    if not all(credenciales):
        if settings.DEBUG:
            logger.info("Correo de activación de desarrollo para %s:\n%s", destinatario, cuerpo)
            return
        raise ErrorEnvioActivacion("Faltan las credenciales OAuth de Gmail API.")

    token_solicitud = Request(
        "https://oauth2.googleapis.com/token",
        data=urlencode({
            "client_id": settings.GMAIL_API_CLIENT_ID,
            "client_secret": settings.GMAIL_API_CLIENT_SECRET,
            "refresh_token": settings.GMAIL_API_REFRESH_TOKEN,
            "grant_type": "refresh_token",
        }).encode("ascii"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    token = _solicitar_json(token_solicitud).get("access_token")
    if not token:
        raise ErrorEnvioActivacion("Google no entregó un token de acceso para Gmail API.")

    mensaje = EmailMessage()
    mensaje["To"] = destinatario
    mensaje["From"] = settings.GMAIL_EMAIL
    mensaje["Subject"] = asunto
    mensaje.set_content(cuerpo)
    raw = base64.urlsafe_b64encode(mensaje.as_bytes()).decode("ascii").rstrip("=")
    correo_solicitud = Request(
        "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
        data=json.dumps({"raw": raw}).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    resultado = _solicitar_json(correo_solicitud)
    if not resultado.get("id"):
        raise ErrorEnvioActivacion("Gmail API no confirmó el envío del correo.")


def enviar_correo_activacion(request, usuario):
    uid = urlsafe_base64_encode(force_bytes(usuario.pk))
    token = default_token_generator.make_token(usuario)
    enlace = request.build_absolute_uri(
        reverse("activar_cuenta", kwargs={"uidb64": uid, "token": token})
    )
    mensaje = (
        f"Hola {usuario.first_name},\n\n"
        "Confirma tu correo y activa tu cuenta abriendo este enlace:\n"
        f"{enlace}\n\n"
        "Si no solicitaste esta cuenta, ignora este mensaje."
    )
    try:
        _enviar_con_gmail_api(usuario.email, "Activa tu cuenta de Patitas del Valle", mensaje)
    except ErrorEnvioActivacion:
        raise
    except Exception as error:
        logger.exception("Error inesperado enviando el correo de activación mediante Gmail API.")
        raise ErrorEnvioActivacion from error
