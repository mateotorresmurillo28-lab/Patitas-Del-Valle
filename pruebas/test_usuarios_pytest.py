import pytest
from django.contrib.auth.models import Group
from django.urls import reverse

from app_usuarios.models import Perfil
from app_usuarios.views import validar_registro


@pytest.mark.django_db
@pytest.mark.parametrize("datos,clave,clave2,es_valido", [
    ({"username": "ana", "first_name": "Ana", "email": "ana@correo.example", "telefono": "3001234567"}, "ClaveSegura#2026", "ClaveSegura#2026", True),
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
def test_formulario_registro_crea_usuario_perfil_y_rol_cliente(client, django_user_model):
    respuesta = client.post(reverse("registro"), {
        "username": "ana_prueba", "first_name": "Ana", "last_name": "Ejemplo",
        "email": "ana@correo.example", "telefono": "3001234567", "direccion": "Calle Ficticia 123",
        "barrio": "Barrio Prueba", "password": "ClaveSegura#2026", "password2": "ClaveSegura#2026",
    })
    usuario = django_user_model.objects.get(username="ana_prueba")
    assert respuesta.status_code == 302
    assert Perfil.objects.filter(usuario=usuario, telefono="3001234567").exists()
    assert usuario.groups.filter(name="Cliente").exists()


@pytest.mark.django_db
def test_perfil_requiere_sesion(client):
    respuesta = client.get(reverse("perfil"))
    assert respuesta.status_code == 302
    assert "/usuarios/login/" in respuesta.url


@pytest.mark.django_db
def test_cliente_autenticado_puede_ver_perfil(cliente_con_sesion):
    assert cliente_con_sesion.get(reverse("perfil")).status_code == 200
