import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode


class ErrorEnvioActivacion(Exception):
    """El correo de activación no pudo salir por el backend configurado."""


def _enviar_por_resend(usuario, enlace):
    cuerpo = (
        f"Hola {usuario.first_name},\n\n"
        "Confirma tu correo y activa tu cuenta abriendo este enlace:\n"
        f"{enlace}\n\n"
        "Si no solicitaste esta cuenta, ignora este mensaje."
    )
    solicitud = Request(
        "https://api.resend.com/emails",
        data=json.dumps({
            "from": settings.DEFAULT_FROM_EMAIL,
            "to": [usuario.email],
            "subject": "Activa tu cuenta de Patitas del Valle",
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
        raise ErrorEnvioActivacion(f"Resend devolvió HTTP {error.code}: {detalle}") from error
    except (URLError, TimeoutError, OSError) as error:
        raise ErrorEnvioActivacion("No se pudo conectar con la API de correo.") from error
    if not resultado.get("id"):
        raise ErrorEnvioActivacion("Resend no confirmó el envío del correo.")


def enviar_correo_activacion(request, usuario):
    uid = urlsafe_base64_encode(force_bytes(usuario.pk))
    token = default_token_generator.make_token(usuario)
    enlace = request.build_absolute_uri(
        reverse("activar_cuenta", kwargs={"uidb64": uid, "token": token})
    )
    if settings.RESEND_API_KEY:
        _enviar_por_resend(usuario, enlace)
        return

    mensaje = (
        f"Hola {usuario.first_name},\n\n"
        "Confirma tu correo y activa tu cuenta abriendo este enlace:\n"
        f"{enlace}\n\n"
        "Si no solicitaste esta cuenta, ignora este mensaje."
    )
    try:
        enviados = send_mail(
            "Activa tu cuenta de Patitas del Valle",
            mensaje,
            None,
            [usuario.email],
            fail_silently=False,
        )
    except Exception as error:
        raise ErrorEnvioActivacion from error
    if enviados != 1:
        raise ErrorEnvioActivacion("El backend no confirmó el envío del correo.")


def enviar_codigo_verificacion(email, nombre, codigo):
    """Envía un OTP real por Resend HTTPS o SMTP autenticado; nunca lo imprime."""
    asunto = "Tu código de verificación · Patitas del Valle"
    cuerpo = (
        f"Hola {nombre},\n\n"
        f"Tu código de verificación es: {codigo}\n\n"
        "Vence en 10 minutos y solo puede utilizarse una vez. "
        "Si no solicitaste una cuenta, ignora este mensaje."
    )
    if settings.RESEND_API_KEY:
        solicitud = Request(
            "https://api.resend.com/emails",
            data=json.dumps({
                "from": settings.DEFAULT_FROM_EMAIL,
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
            raise ErrorEnvioActivacion(f"Resend devolvió HTTP {error.code}: {detalle}") from error
        except (URLError, TimeoutError, OSError) as error:
            raise ErrorEnvioActivacion("No se pudo conectar con el servicio de correo.") from error
        if not resultado.get("id"):
            raise ErrorEnvioActivacion("El servicio de correo no confirmó el envío.")
        return

    backend_consola = "django.core.mail.backends.console.EmailBackend"
    backend_smtp = "django.core.mail.backends.smtp.EmailBackend"
    if settings.EMAIL_BACKEND == backend_consola:
        raise ErrorEnvioActivacion("El backend de consola no está permitido para verificar correos.")
    if settings.EMAIL_BACKEND == backend_smtp and not all((
        settings.EMAIL_HOST, settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD,
    )):
        raise ErrorEnvioActivacion("Configura Resend o las credenciales SMTP antes de enviar códigos.")
    try:
        enviados = send_mail(
            asunto, cuerpo, settings.DEFAULT_FROM_EMAIL, [email], fail_silently=False,
        )
    except Exception as error:
        raise ErrorEnvioActivacion("No se pudo enviar el código por SMTP.") from error
    if enviados != 1:
        raise ErrorEnvioActivacion("El servidor SMTP no confirmó el envío.")
