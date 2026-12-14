from decimal import Decimal

import pytest
from django.urls import reverse

from app_agenda.models import Cita
from app_pedidos.models import DetallePedido, Pedido
from conftest import proxima_fecha


@pytest.mark.django_db
def test_admin_muestra_cliente_y_productos_del_pedido(admin_client, django_user_model, cliente, producto):
    administrador = django_user_model.objects.create_superuser(
        "admin_operaciones", "admin.operaciones@correo.example", "ClaveSegura#2026"
    )
    admin_client.force_login(administrador)
    pedido = Pedido.objects.create(
        cliente=cliente, direccion_entrega="Calle Ficticia 123", total=Decimal("200000")
    )
    DetallePedido.objects.create(
        pedido=pedido, producto=producto, nombre_producto=producto.nombre,
        precio_unitario=producto.precio, cantidad=2,
    )

    respuesta = admin_client.get(reverse("admin:app_pedidos_pedido_changelist"))

    assert respuesta.status_code == 200
    assert cliente.username in respuesta.content.decode()
    assert f"{producto.nombre} × 2" in respuesta.content.decode()


@pytest.mark.django_db
def test_admin_muestra_datos_y_observaciones_de_la_cita(
    admin_client, django_user_model, cliente, servicio, mascota
):
    administrador = django_user_model.objects.create_superuser(
        "admin_citas", "admin.citas@correo.example", "ClaveSegura#2026"
    )
    admin_client.force_login(administrador)
    Cita.objects.create(
        cliente=cliente, mascota=mascota, servicio=servicio,
        fecha_hora=proxima_fecha(1, 10, 0), observaciones="Requiere manejo tranquilo",
    )

    respuesta = admin_client.get(reverse("admin:app_agenda_cita_changelist"))
    contenido = respuesta.content.decode()

    assert respuesta.status_code == 200
    assert cliente.username in contenido
    assert mascota.nombre in contenido
    assert servicio.nombre in contenido
    assert "Requiere manejo tranquilo" in contenido
