from decimal import Decimal

import pytest
from django.contrib.admin.sites import AdminSite
from django.test import RequestFactory
from django.urls import reverse

from app_catalogo.models import Producto
from app_pedidos import carrito
from app_pedidos.admin import PedidoAdmin
from app_pedidos.models import DetallePedido, Pedido


@pytest.mark.django_db
def test_crear_pedido_descuenta_inventario_y_guarda_detalles(cliente_con_sesion, cliente, producto):
    sesion = cliente_con_sesion.session
    sesion["carrito"] = {str(producto.id): 2}
    sesion.save()
    url = reverse("confirmar_pedido")
    token = cliente_con_sesion.get(url).context["clave_compra"]
    respuesta = cliente_con_sesion.post(url, {"direccion_entrega": "Calle Ficticia 123", "metodo_pago": "CONTRAENTREGA", "clave_compra": token})
    producto.refresh_from_db()
    pedido = Pedido.objects.get(cliente=cliente)
    assert respuesta.status_code == 302
    assert producto.stock == 3
    assert pedido.detalles.count() == 1


@pytest.mark.django_db
def test_compra_combina_producto_y_servicio_en_un_pedido(cliente_con_sesion, cliente, producto, servicio, mascota):
    from conftest import proxima_fecha

    fecha_hora = proxima_fecha(1, 10, 0)
    sesion = cliente_con_sesion.session
    sesion["carrito"] = {str(producto.id): 1}
    sesion.save()
    respuesta_agenda = cliente_con_sesion.post(reverse("agendar", args=[servicio.id]), {
        "mascota": mascota.id,
        "fecha": fecha_hora.strftime("%Y-%m-%d"),
        "hora": fecha_hora.strftime("%H:%M"),
    })
    assert respuesta_agenda.status_code == 302
    assert cliente_con_sesion.session["carrito"] == {str(producto.id): 1}

    url = reverse("confirmar_pedido")
    token = cliente_con_sesion.get(url).context["clave_compra"]
    respuesta = cliente_con_sesion.post(url, {
        "direccion_entrega": "Calle Ficticia 123",
        "metodo_pago": "CONTRAENTREGA",
        "clave_compra": token,
    })

    pedido = Pedido.objects.get(cliente=cliente)
    producto.refresh_from_db()
    assert respuesta.status_code == 302
    assert pedido.total == producto.precio + servicio.precio
    assert pedido.detalles.count() == 2
    assert producto.stock == 4
    assert pedido.detalles.filter(servicio=servicio, cita__mascota=mascota).exists()


@pytest.mark.django_db
def test_pedido_sin_direccion_no_se_crea(cliente_con_sesion, cliente, producto):
    sesion = cliente_con_sesion.session
    sesion["carrito"] = {str(producto.id): 1}
    sesion.save()
    url = reverse("confirmar_pedido")
    token = cliente_con_sesion.get(url).context["clave_compra"]
    cliente_con_sesion.post(url, {"direccion_entrega": "", "metodo_pago": "CONTRAENTREGA", "clave_compra": token})
    assert Pedido.objects.filter(cliente=cliente).count() == 0


@pytest.mark.django_db
def test_pedido_congela_precio(cliente_con_sesion, cliente, producto):
    sesion = cliente_con_sesion.session
    sesion["carrito"] = {str(producto.id): 1}
    sesion.save()
    url = reverse("confirmar_pedido")
    token = cliente_con_sesion.get(url).context["clave_compra"]
    cliente_con_sesion.post(url, {"direccion_entrega": "Calle Ficticia 123", "metodo_pago": "CONTRAENTREGA", "clave_compra": token})
    detalle = DetallePedido.objects.get(pedido__cliente=cliente)
    producto.precio = Decimal("150000")
    producto.save()
    detalle.refresh_from_db()
    assert detalle.precio_unitario == Decimal("100000")


@pytest.mark.django_db
def test_cliente_no_ve_pedido_de_otro(cliente_con_sesion, otro_cliente, producto):
    pedido = Pedido.objects.create(cliente=otro_cliente, direccion_entrega="Dirección inventada 55", total=Decimal("25000"))
    respuesta = cliente_con_sesion.get(reverse("detalle_pedido", args=[pedido.id]))
    assert respuesta.status_code == 404


@pytest.mark.django_db
def test_reenvio_de_confirmacion_no_duplica_pedido(cliente_con_sesion, cliente, producto):
    sesion = cliente_con_sesion.session
    sesion["carrito"] = {str(producto.id): 1}
    sesion.save()
    url = reverse("confirmar_pedido")
    token = cliente_con_sesion.get(url).context["clave_compra"]
    datos = {"direccion_entrega": "Calle Ficticia 123", "metodo_pago": "CONTRAENTREGA", "clave_compra": token}
    primera = cliente_con_sesion.post(url, datos)
    segunda = cliente_con_sesion.post(url, datos)
    assert primera.status_code == 302
    assert segunda.status_code == 302
    assert Pedido.objects.filter(cliente=cliente).count() == 1


@pytest.mark.django_db
def test_administrador_no_puede_crear_pedidos_sin_detalles(rf):
    admin_pedidos = PedidoAdmin(Pedido, AdminSite())
    assert admin_pedidos.has_add_permission(rf.get("/admin/")) is False


@pytest.mark.django_db
def test_cancelar_pedido_desde_admin_devuelve_inventario(cliente, producto, rf):
    producto.stock = 3
    producto.save(update_fields=["stock"])
    pedido = Pedido.objects.create(cliente=cliente, direccion_entrega="Calle Ficticia 123", total=Decimal("200000"))
    DetallePedido.objects.create(pedido=pedido, producto=producto, nombre_producto=producto.nombre, precio_unitario=producto.precio, cantidad=2)
    pedido.estado = "CANCELADO"
    admin_pedidos = PedidoAdmin(Pedido, AdminSite())
    admin_pedidos.save_model(rf.post("/admin/"), pedido, form=None, change=True)
    producto.refresh_from_db()
    assert producto.stock == 5
