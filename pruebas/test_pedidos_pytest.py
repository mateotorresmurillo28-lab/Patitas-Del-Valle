from decimal import Decimal

import pytest
from django.urls import reverse

from app_catalogo.models import Producto
from app_pedidos import carrito
from app_pedidos.models import DetallePedido, Pedido


@pytest.mark.django_db
def test_crear_pedido_descuenta_inventario_y_guarda_detalles(cliente_con_sesion, cliente, producto):
    sesion = cliente_con_sesion.session
    sesion["carrito"] = {str(producto.id): 2}
    sesion.save()
    respuesta = cliente_con_sesion.post(reverse("confirmar_pedido"), {"direccion_entrega": "Calle Ficticia 123", "metodo_pago": "CONTRAENTREGA"})
    producto.refresh_from_db()
    pedido = Pedido.objects.get(cliente=cliente)
    assert respuesta.status_code == 302
    assert producto.stock == 3
    assert pedido.detalles.count() == 1


@pytest.mark.django_db
def test_pedido_sin_direccion_no_se_crea(cliente_con_sesion, cliente, producto):
    sesion = cliente_con_sesion.session
    sesion["carrito"] = {str(producto.id): 1}
    sesion.save()
    cliente_con_sesion.post(reverse("confirmar_pedido"), {"direccion_entrega": "", "metodo_pago": "CONTRAENTREGA"})
    assert Pedido.objects.filter(cliente=cliente).count() == 0


@pytest.mark.django_db
def test_pedido_congela_precio(cliente_con_sesion, cliente, producto):
    sesion = cliente_con_sesion.session
    sesion["carrito"] = {str(producto.id): 1}
    sesion.save()
    cliente_con_sesion.post(reverse("confirmar_pedido"), {"direccion_entrega": "Calle Ficticia 123", "metodo_pago": "CONTRAENTREGA"})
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
