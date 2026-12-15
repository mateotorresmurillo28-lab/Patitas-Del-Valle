import json
import logging
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

logger = logging.getLogger(__name__)


class ErrorEnvioActivacion(Exception):
    """El correo de activación no pudo salir por el backend configurado."""


def _enviar_por_resend(email, asunto, cuerpo):
    solicitud = Request(
        "https://api.resend.com/emails",
        data=json.dumps({
            "from": settings.EMAIL_FROM,
            "to": [email],
            "subject": asunto,
            "text": cuerpo,
        }).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.RESEND_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(solicitud, timeout=15) as respuesta:
            resultado = json.loads(respuesta.read().decode("utf-8"))
    except HTTPError as error:
        detalle = error.read().decode("utf-8", errors="replace")
        try:
            respuesta_error = json.loads(detalle)
        except json.JSONDecodeError:
            respuesta_error = {}
        if not isinstance(respuesta_error, dict):
            respuesta_error = {}
        codigo = respuesta_error.get("name") or respuesta_error.get("type") or "error_api"
        mensaje = respuesta_error.get("message") or "Resend rechazó la solicitud."
        logger.warning("Resend rechazó el envío (HTTP %s, %s): %s", error.code, codigo, mensaje)
        raise ErrorEnvioActivacion(f"Resend devolvió HTTP {error.code} ({codigo}): {mensaje}") from error
    except (URLError, TimeoutError, OSError) as error:
        razon = getattr(error, "reason", None)
        logger.warning("No se pudo conectar con la API de Resend: %s", razon or type(error).__name__)
        raise ErrorEnvioActivacion("No se pudo conectar con la API de Resend.") from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        logger.warning("Resend devolvió una respuesta que no es JSON válido.")
        raise ErrorEnvioActivacion("Resend devolvió una respuesta no válida.") from error
    if not isinstance(resultado, dict) or not resultado.get("id"):
        logger.warning("Resend no incluyó el identificador del correo en su respuesta.")
        raise ErrorEnvioActivacion("Resend no confirmó el envío del correo.")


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
    asunto = "Activa tu cuenta de Patitas del Valle"
    if settings.RESEND_API_KEY:
        _enviar_por_resend(usuario.email, asunto, mensaje)
        return
    try:
        enviados = send_mail(
            asunto, mensaje, settings.EMAIL_FROM, [usuario.email], fail_silently=False,
        )
    except Exception as error:
        raise ErrorEnvioActivacion from error
    if enviados != 1:
        raise ErrorEnvioActivacion("El backend no confirmó el envío del correo.")


def enviar_codigo_verificacion(email, nombre, codigo):
    """Envía el OTP por Resend HTTPS; el código nunca se imprime."""
    asunto = "Tu código de verificación · Patitas del Valle"
    cuerpo = (
        f"Hola {nombre},\n\n"
        f"Tu código de verificación es: {codigo}\n\n"
        "Vence en 10 minutos y solo puede utilizarse una vez. "
        "Si no solicitaste una cuenta, ignora este mensaje."
    )
    if settings.RESEND_API_KEY:
        _enviar_por_resend(email, asunto, cuerpo)
        return

    if settings.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend":
        raise ErrorEnvioActivacion("Configura Resend antes de intentar un registro con verificación.")
    try:
        enviados = send_mail(
            asunto, cuerpo, settings.EMAIL_FROM, [email], fail_silently=False,
        )
    except Exception as error:
        raise ErrorEnvioActivacion("No se pudo enviar el código por el backend configurado.") from error
    if enviados != 1:
        raise ErrorEnvioActivacion("El backend no confirmó el envío.")
