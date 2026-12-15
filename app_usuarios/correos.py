import logging

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

logger = logging.getLogger(__name__)


class ErrorEnvioActivacion(Exception):
    """El correo de activación no pudo salir por el backend configurado."""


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
    if (
        not settings.DEBUG
        and settings.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend"
    ):
        raise ErrorEnvioActivacion("Falta configurar la cuenta y contraseña de aplicación de Gmail.")
    try:
        enviados = send_mail(
            asunto, mensaje, None, [usuario.email], fail_silently=False,
        )
    except Exception as error:
        raise ErrorEnvioActivacion from error
    if enviados != 1:
        raise ErrorEnvioActivacion("El backend no confirmó el envío del correo.")
