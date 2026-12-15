import base64
import json
from io import BytesIO
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

import pytest
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from app_usuarios.models import Perfil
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
def test_formulario_registro_crea_usuario_perfil_y_rol_cliente(client, django_user_model):
    with patch("app_usuarios.correos._enviar_con_gmail_api") as enviar:
        respuesta = client.post(reverse("registro"), {
            "username": "ana_prueba", "first_name": "Ana", "last_name": "Ejemplo",
            "email": "ana@correo.example", "email2": "ana@correo.example", "telefono": "3001234567", "direccion": "Calle Ficticia 123",
            "barrio": "Barrio Prueba", "password": "ClaveSegura#2026", "password2": "ClaveSegura#2026",
        })
    usuario = django_user_model.objects.get(username="ana_prueba")
    assert respuesta.status_code == 302
    assert respuesta.url == reverse("login")
    assert not usuario.is_active
    assert enviar.call_count == 1
    assert enviar.call_args.args[0] == usuario.email
    assert "/usuarios/activar/" in enviar.call_args.args[2]
    assert Perfil.objects.filter(usuario=usuario, telefono="3001234567").exists()
    assert usuario.groups.filter(name="Cliente").exists()


@pytest.mark.django_db
def test_enlace_de_correo_activa_cuenta_y_envia_al_inicio(client, django_user_model):
    with patch("app_usuarios.correos._enviar_con_gmail_api") as enviar:
        respuesta = client.post(reverse("registro"), {
            "username": "ana_activacion", "first_name": "Ana", "last_name": "Ejemplo",
            "email": "ana.activacion@correo.example", "email2": "ana.activacion@correo.example",
            "telefono": "3001234567", "direccion": "Calle Ficticia 123", "barrio": "Centro",
            "password": "ClaveSegura#2026", "password2": "ClaveSegura#2026",
        })
    usuario = django_user_model.objects.get(username="ana_activacion")
    enlace = next(line for line in enviar.call_args.args[2].splitlines() if "/usuarios/activar/" in line)
    assert "_auth_user_id" not in client.session
    assert not client.login(username="ana_activacion", password="ClaveSegura#2026")
    activacion = client.get(enlace)
    usuario.refresh_from_db()
    assert respuesta.url == reverse("login")
    assert activacion.status_code == 302
    assert activacion.url == reverse("inicio")
    assert usuario.is_active
    assert client.login(username="ana_activacion", password="ClaveSegura#2026")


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
    with patch("app_usuarios.correos._enviar_con_gmail_api", side_effect=OSError("HTTPS no disponible")):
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
@override_settings(
    GMAIL_EMAIL="remitente@gmail.com",
    GMAIL_API_CLIENT_ID="oauth-client-id",
    GMAIL_API_CLIENT_SECRET="oauth-client-secret",
    GMAIL_API_REFRESH_TOKEN="oauth-refresh-token",
)
def test_gmail_api_envia_mensaje_por_https():
    respuesta_token = MagicMock()
    respuesta_token.read.return_value = b'{"access_token":"access-token"}'
    respuesta_token.__enter__.return_value = respuesta_token
    respuesta_envio = MagicMock()
    respuesta_envio.read.return_value = b'{"id":"gmail-message-id"}'
    respuesta_envio.__enter__.return_value = respuesta_envio

    with patch("app_usuarios.correos.urlopen", side_effect=[respuesta_token, respuesta_envio]) as urlopen:
        from app_usuarios.correos import _enviar_con_gmail_api
        _enviar_con_gmail_api("cliente@gmail.com", "Activa tu cuenta", "Abre el enlace de activación")

    token_request, send_request = [call.args[0] for call in urlopen.call_args_list]
    payload = json.loads(send_request.data.decode("utf-8"))
    relleno = "=" * (-len(payload["raw"]) % 4)
    mensaje = base64.urlsafe_b64decode(payload["raw"] + relleno).decode("utf-8")
    assert token_request.full_url == "https://oauth2.googleapis.com/token"
    assert send_request.full_url == "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
    assert send_request.get_header("Authorization") == "Bearer access-token"
    assert "To: cliente@gmail.com" in mensaje
    assert "Abre el enlace de activación" in mensaje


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
