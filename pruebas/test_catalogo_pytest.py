import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_catalogo_muestra_producto_disponible(client, producto):
    assert client.get(reverse("lista_productos")).status_code == 200


@pytest.mark.django_db
def test_catalogo_oculta_producto_no_disponible(client, producto_agotado):
    respuesta = client.get(reverse("lista_productos"))
    assert producto_agotado.nombre not in respuesta.content.decode()


@pytest.mark.django_db
def test_catalogo_producto_inexistente_responde_404(client):
    assert client.get(reverse("detalle_producto", args=[98765])).status_code == 404
