import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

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
    respuesta = client.post(reverse("registro"), {
        "username": "ana_prueba", "first_name": "Ana", "last_name": "Ejemplo",
        "email": "ana@correo.example", "email2": "ana@correo.example", "telefono": "3001234567", "direccion": "Calle Ficticia 123",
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
