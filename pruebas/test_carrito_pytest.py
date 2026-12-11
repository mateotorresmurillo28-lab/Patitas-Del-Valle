import pytest
from django.urls import reverse

from app_pedidos import carrito


@pytest.mark.django_db
def test_carrito_guarda_producto_en_sesion(client, producto):
    respuesta = client.post(reverse("agregar_al_carrito", args=[producto.id]), {"cantidad": "2"})
    assert respuesta.status_code == 302
    assert client.session["carrito"] == {str(producto.id): 2}


@pytest.mark.django_db
def test_carrito_no_supera_stock(client, producto):
    client.post(reverse("agregar_al_carrito", args=[producto.id]), {"cantidad": "4"})
    client.post(reverse("agregar_al_carrito", args=[producto.id]), {"cantidad": "2"})
    assert client.session["carrito"][str(producto.id)] == 4


@pytest.mark.django_db
@pytest.mark.parametrize("cantidad", ["abc", "", "0"], ids=["texto", "vacio", "cero"])
def test_cantidad_invalida_no_rompe_y_usa_minimo_uno(client, producto, cantidad):
    assert client.post(reverse("agregar_al_carrito", args=[producto.id]), {"cantidad": cantidad}).status_code == 302
    assert client.session["carrito"][str(producto.id)] == 1


@pytest.mark.django_db
def test_agregar_carrito_exige_post(client, producto):
    assert client.get(reverse("agregar_al_carrito", args=[producto.id])).status_code == 405


@pytest.mark.django_db
def test_total_y_vaciar_carrito(client, producto):
    sesion = client.session
    sesion["carrito"] = {str(producto.id): 2}
    sesion.save()
    respuesta = client.get(reverse("ver_carrito"))
    assert respuesta.status_code == 200
    assert respuesta.context["total"] == producto.precio * 2
    assert client.post(reverse("vaciar_carrito")).status_code == 302
    assert client.session["carrito"] == {}
