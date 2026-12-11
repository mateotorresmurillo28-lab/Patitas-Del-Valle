from datetime import timedelta

import pytest
from django.utils import timezone

from app_catalogo.models import Categoria, Producto, Servicio
from app_usuarios.models import Mascota

CLAVE = "ClaveSegura#2026"


@pytest.fixture
def categoria(db):
    return Categoria.objects.create(nombre="Alimento de prueba")


@pytest.fixture
def producto(categoria):
    return Producto.objects.create(nombre="Concentrado de prueba", descripcion="Producto ficticio.", precio=100000, stock=5, categoria=categoria)


@pytest.fixture
def producto_agotado(categoria):
    return Producto.objects.create(nombre="Juguete no disponible de prueba", precio=12000, stock=0, categoria=categoria, disponible=False)


@pytest.fixture
def cliente(db, django_user_model):
    return django_user_model.objects.create_user(username="ana_prueba", first_name="Ana", email="ana@correo.example", password=CLAVE)


@pytest.fixture
def otro_cliente(db, django_user_model):
    return django_user_model.objects.create_user(username="luis_prueba", first_name="Luis", email="luis@correo.example", password=CLAVE)


@pytest.fixture
def cliente_con_sesion(client, cliente):
    client.force_login(cliente)
    return client


@pytest.fixture
def servicio(db):
    return Servicio.objects.create(nombre="Baño de prueba", tipo="PELUQUERIA", precio=65000, activo=True)


@pytest.fixture
def mascota(cliente):
    return Mascota.objects.create(propietario=cliente, nombre="Rocky de prueba", especie="PERRO")


def proxima_fecha(dia_semana, hora=10, minuto=0):
    """Próxima fecha futura (mínimo mañana) en el día pedido; lunes=0, domingo=6."""
    ahora = timezone.localtime()
    dias = (dia_semana - ahora.weekday()) % 7 or 7
    return (ahora + timedelta(days=dias)).replace(hour=hora, minute=minuto, second=0, microsecond=0)
