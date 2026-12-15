import json
import re
from io import BytesIO
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

import pytest
from django.core import mail
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from app_usuarios.models import Perfil, RegistroPendiente
from app_usuarios.views import validar_registro


@pytest.mark.django_db
@pytest.mark.parametrize("datos,clave,clave2,es_valido", [
    ({"username": "ana", "first_name": "Ana", "last_name": "Prueba", "email": "ana@correo.example", "telefono": "3001234567", "direccion": "Calle 123", "barrio": "Centro"}, "ClaveSegura#2026", "ClaveSegura#2026", True),
    ({"username": "", "first_name": "Ana", "email": "ana@correo.example"}, "ClaveSegura#2026", "ClaveSegura#2026", False),
    ({"username": "luz", "first_name": "Luz", "email": "no-es-correo"}, "ClaveSegura#2026", "ClaveSegura#2026", False),
], ids=["registro-valido", "usuario-vacio", "correo-invalido"])
def test_validar_registro(datos, clave, clave2, es_valido):
    assert (validar_registro(datos, clave, clave2) == []) is es_valido


@pytest.mark.django_db
def test_validar_registro_rechaza_contrasenas_distintas():
    errores = validar_registro({"username": "ana", "first_name": "Ana", "email": "ana@correo.example"}, "ClaveSegura#2026", "OtraClave#2026")
    assert any("no coinciden" in error for error in errores)


@pytest.mark.django_db
def test_registro_rechaza_correo_de_confirmacion_distinto():
    datos = {"username": "cuenta", "first_name": "Ana", "last_name": "Prueba", "email": "ana@correo.example", "telefono": "3001234567", "direccion": "Calle 123", "barrio": "Centro"}
    errores = validar_registro(datos, "ClaveSegura#2026", "ClaveSegura#2026", "otra@correo.example")
    assert any("correos" in error for error in errores)


@pytest.mark.django_db
def test_registro_requiere_campos_de_contacto(client):
    respuesta = client.post(reverse("registro"), {
        "username": "cuenta_vacia", "first_name": "Ana", "last_name": "Prueba",
        "email": "ana@correo.example", "email2": "ana@correo.example",
        "password": "ClaveSegura#2026", "password2": "ClaveSegura#2026",
    })
    assert respuesta.status_code == 200
    assert respuesta.context["errores"]
    assert not get_user_model().objects.filter(username="cuenta_vacia").exists()


@pytest.mark.django_db
@pytest.mark.parametrize("campo,valor", [("email", "   "), ("telefono", "   "), ("direccion", "   ")])
def test_registro_rechaza_contacto_compuesto_solo_por_espacios(client, campo, valor):
    datos = {
        "username": f"sin_{campo}", "first_name": "Ana", "last_name": "Prueba",
        "email": "ana@correo.example", "email2": "ana@correo.example",
        "telefono": "3001234567", "direccion": "Calle Ficticia 123", "barrio": "Centro",
        "password": "ClaveSegura#2026", "password2": "ClaveSegura#2026",
    }
    datos[campo] = valor
    respuesta = client.post(reverse("registro"), datos)
    assert respuesta.status_code == 200
    assert respuesta.context["errores"]
    assert not get_user_model().objects.filter(username=f"sin_{campo}").exists()


@pytest.mark.django_db
@pytest.mark.parametrize("password,password2", [("        ", "        "), ("ClaveSegura#2026", "        ")])
def test_registro_rechaza_contrasenas_obligatorias_en_blanco(client, password, password2):
    respuesta = client.post(reverse("registro"), {
        "username": "clave_blanca", "first_name": "Ana", "last_name": "Prueba",
        "email": "clave.blanca@correo.example", "email2": "clave.blanca@correo.example",
        "telefono": "3001234567", "direccion": "Calle Ficticia 123", "barrio": "Centro",
        "password": password, "password2": password2,
    })

    assert respuesta.status_code == 200
    assert respuesta.context["errores"]
    assert not get_user_model().objects.filter(username="clave_blanca").exists()


@pytest.mark.django_db
def test_registro_rechaza_correo_duplicado(client, cliente):
    respuesta = client.post(reverse("registro"), {
        "username": "otra_cuenta", "first_name": "Otra", "last_name": "Persona",
        "email": cliente.email, "email2": cliente.email, "telefono": "3001234567",
        "direccion": "Calle Ficticia 123", "barrio": "Centro",
        "password": "ClaveSegura#2026", "password2": "ClaveSegura#2026",
    })
    assert respuesta.status_code == 200
    assert any("correo" in error for error in respuesta.context["errores"])


@pytest.mark.django_db
def test_registro_rechaza_usuario_duplicado_sin_distinguir_mayusculas(cliente):
    datos = {"username": cliente.username.upper(), "first_name": "Otra", "last_name": "Persona", "email": "otra@correo.example", "telefono": "3001234567", "direccion": "Calle 123", "barrio": "Centro"}
    errores = validar_registro(datos, "ClaveSegura#2026", "ClaveSegura#2026", datos["email"])
    assert any("usuario" in error for error in errores)


@pytest.mark.django_db
@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_formulario_registro_crea_usuario_perfil_y_rol_cliente(client, django_user_model):
    respuesta = client.post(reverse("registro"), {
        "username": "ana_prueba", "first_name": "Ana", "last_name": "Ejemplo",
        "email": "ana@correo.example", "email2": "ana@correo.example", "telefono": "3001234567", "direccion": "Calle Ficticia 123",
        "barrio": "Barrio Prueba", "password": "ClaveSegura#2026", "password2": "ClaveSegura#2026",
    })
    assert respuesta.status_code == 302
    assert respuesta.url == reverse("verificar_codigo")
    assert not django_user_model.objects.filter(username="ana_prueba").exists()
    pendiente = RegistroPendiente.objects.get(username="ana_prueba")
    assert len(mail.outbox) == 1
    codigo = re.search(r"(?<!\d)\d{6}(?!\d)", mail.outbox[0].body).group()
    verificacion = client.post(reverse("verificar_codigo"), {"codigo": codigo})
    usuario = django_user_model.objects.get(username="ana_prueba")
    assert verificacion.status_code == 302 and verificacion.url == reverse("login")
    assert usuario.is_active
    assert Perfil.objects.filter(usuario=usuario, telefono="3001234567").exists()
    assert usuario.groups.filter(name="Cliente").exists()
    assert not RegistroPendiente.objects.filter(pk=pendiente.pk).exists()


@pytest.mark.django_db
@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_codigo_de_correo_activa_cuenta_y_es_de_un_solo_uso(client, django_user_model):
    respuesta = client.post(reverse("registro"), {
        "username": "ana_activacion", "first_name": "Ana", "last_name": "Ejemplo",
        "email": "ana.activacion@correo.example", "email2": "ana.activacion@correo.example",
        "telefono": "3001234567", "direccion": "Calle Ficticia 123", "barrio": "Centro",
        "password": "ClaveSegura#2026", "password2": "ClaveSegura#2026",
    })
    pendiente = RegistroPendiente.objects.get(username="ana_activacion")
    codigo = re.search(r"(?<!\d)\d{6}(?!\d)", mail.outbox[0].body).group()
    assert "_auth_user_id" not in client.session
    assert not client.login(username="ana_activacion", password="ClaveSegura#2026")
    activacion = client.post(reverse("verificar_codigo"), {"codigo": codigo})
    usuario = django_user_model.objects.get(username="ana_activacion")
    assert respuesta.url == reverse("verificar_codigo")
    assert activacion.status_code == 302 and activacion.url == reverse("login")
    assert usuario.is_active
    assert client.login(username="ana_activacion", password="ClaveSegura#2026")
    repetido = client.post(reverse("verificar_codigo"), {"codigo": codigo})
    assert repetido.url == reverse("registro")
    assert not RegistroPendiente.objects.filter(pk=pendiente.pk).exists()


@pytest.mark.django_db
def test_enlace_de_activacion_invalido_no_activa_la_cuenta(client, django_user_model):
    usuario = django_user_model.objects.create_user(
        username="cuenta_pendiente", email="pendiente@correo.example", password="ClaveSegura#2026",
        is_active=False,
    )
    uid = urlsafe_base64_encode(force_bytes(usuario.pk))
    respuesta = client.get(reverse("activar_cuenta", args=[uid, "token-invalido"]))
    usuario.refresh_from_db()

    assert respuesta.status_code == 302
    assert respuesta.url == reverse("login")
    assert not usuario.is_active


@pytest.mark.django_db
def test_registro_no_deja_cuenta_si_falla_el_correo(client, django_user_model):
    with patch("app_usuarios.correos.send_mail", side_effect=OSError("SMTP no disponible")):
        respuesta = client.post(reverse("registro"), {
            "username": "sin_correo", "first_name": "Ana", "last_name": "Ejemplo",
            "email": "sin.correo@correo.example", "email2": "sin.correo@correo.example",
            "telefono": "3001234567", "direccion": "Calle Ficticia 123", "barrio": "Centro",
            "password": "ClaveSegura#2026", "password2": "ClaveSegura#2026",
        })
    assert respuesta.status_code == 200
    assert respuesta.context["errores"]
    assert not django_user_model.objects.filter(username="sin_correo").exists()


@pytest.mark.django_db
@override_settings(RESEND_API_KEY="re_prueba", EMAIL_FROM="onboarding@resend.dev")
def test_registro_envia_activacion_por_api_https(client, django_user_model):
    respuesta_api = MagicMock()
    respuesta_api.read.return_value = b'{"id":"correo-prueba"}'
    respuesta_api.__enter__.return_value = respuesta_api
    with patch("app_usuarios.correos.urlopen", return_value=respuesta_api) as enviar:
        respuesta = client.post(reverse("registro"), {
            "username": "ana_resend", "first_name": "Ana", "last_name": "Ejemplo",
            "email": "ana.resend@correo.example", "email2": "ana.resend@correo.example",
            "telefono": "3001234567", "direccion": "Calle Ficticia 123", "barrio": "Centro",
            "password": "ClaveSegura#2026", "password2": "ClaveSegura#2026",
        })

    pendiente = RegistroPendiente.objects.get(username="ana_resend")
    solicitud = enviar.call_args.args[0]
    contenido = json.loads(solicitud.data.decode("utf-8"))
    assert respuesta.status_code == 302
    assert respuesta.url == reverse("verificar_codigo")
    assert solicitud.full_url == "https://api.resend.com/emails"
    assert solicitud.get_header("Authorization") == "Bearer re_prueba"
    assert contenido["from"] == "onboarding@resend.dev"
    assert contenido["to"] == [pendiente.email]
    assert "código de verificación" in contenido["text"]
    assert not django_user_model.objects.filter(username="ana_resend").exists()
    assert RegistroPendiente.objects.filter(pk=pendiente.pk).exists()


@pytest.mark.django_db
@override_settings(RESEND_API_KEY="re_prueba", EMAIL_FROM="onboarding@resend.dev")
def test_error_de_resend_revierte_el_registro(client, django_user_model):
    error_api = HTTPError(
        "https://api.resend.com/emails", 403, "dominio sin verificar", {},
        BytesIO(b'{"message":"sender domain is not verified"}'),
    )
    with patch("app_usuarios.correos.urlopen", side_effect=error_api):
        respuesta = client.post(reverse("registro"), {
            "username": "ana_sin_resend", "first_name": "Ana", "last_name": "Ejemplo",
            "email": "ana.sin.resend@correo.example", "email2": "ana.sin.resend@correo.example",
            "telefono": "3001234567", "direccion": "Calle Ficticia 123", "barrio": "Centro",
            "password": "ClaveSegura#2026", "password2": "ClaveSegura#2026",
        })

    assert respuesta.status_code == 200
    assert respuesta.context["errores"]
    assert not django_user_model.objects.filter(username="ana_sin_resend").exists()


@pytest.mark.django_db
def test_perfil_requiere_sesion(client):
    respuesta = client.get(reverse("perfil"))
    assert respuesta.status_code == 302
    assert "/usuarios/login/" in respuesta.url


@pytest.mark.django_db
def test_cliente_autenticado_puede_ver_perfil(cliente_con_sesion):
    assert cliente_con_sesion.get(reverse("perfil")).status_code == 200


@pytest.mark.django_db
def test_cliente_puede_actualizar_sus_datos(cliente_con_sesion, cliente):
    respuesta = cliente_con_sesion.post(reverse("perfil"), {
        "first_name": "Ana Maria", "last_name": "Ejemplo", "telefono": "3007654321",
        "direccion": "Carrera 10 # 20-30", "barrio": "La Floresta",
    })
    cliente.refresh_from_db()
    assert respuesta.status_code == 302
    assert cliente.first_name == "Ana Maria"
    assert cliente.perfil.telefono == "3007654321"


@pytest.mark.django_db
def test_perfil_rechaza_telefono_invalido_sin_guardar(cliente_con_sesion, cliente):
    respuesta = cliente_con_sesion.post(reverse("perfil"), {
        "first_name": "Ana", "last_name": "Prueba", "telefono": "abc123",
        "direccion": "Carrera 10 # 20-30", "barrio": "Centro",
    })
    cliente.refresh_from_db()
    assert respuesta.status_code == 200
    assert respuesta.context["errores"]
    assert cliente.first_name == "Ana"
