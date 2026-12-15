from decimal import Decimal

import pytest
from django import forms
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse

from app_catalogo.models import Producto, Servicio
from app_pedidos.models import Pedido


@pytest.mark.django_db
@pytest.mark.parametrize("precio", [Decimal("-1"), Decimal("0")])
def test_formulario_modelo_producto_rechaza_precio_no_positivo(producto, precio):
    producto.precio = precio
    with pytest.raises(ValidationError):
        producto.full_clean()


@pytest.mark.django_db
@pytest.mark.parametrize("precio", ["-500000", "0"])
def test_formulario_de_admin_producto_rechaza_precio_no_positivo(producto, precio):
    ModelForm = forms.modelform_factory(Producto, fields="__all__")
    form = ModelForm(data={
        "nombre": producto.nombre,
        "descripcion": producto.descripcion,
        "precio": precio,
        "stock": producto.stock,
        "categoria": producto.categoria_id,
        "disponible": "on",
    }, instance=producto)
    assert not form.is_valid()
    assert "precio" in form.errors


@pytest.mark.django_db
def test_base_de_datos_rechaza_precio_negativo(producto):
    with pytest.raises(IntegrityError), transaction.atomic():
        Producto.objects.filter(pk=producto.pk).update(precio=Decimal("-1"))


@pytest.mark.django_db
def test_carrito_ignora_cantidades_manipuladas_en_sesion(client, producto):
    sesion = client.session
    sesion["carrito"] = {str(producto.pk): -10, "999999": 3}
    sesion.save()
    respuesta = client.get(reverse("ver_carrito"))
    assert respuesta.status_code == 200
    assert respuesta.context["items"] == []
    assert respuesta.context["total"] == Decimal("0")


@pytest.mark.django_db
def test_no_se_crea_pedido_con_carrito_vacio(cliente_con_sesion, cliente):
    respuesta = cliente_con_sesion.post(reverse("confirmar_pedido"), {
        "direccion_entrega": "Calle Ficticia 123", "metodo_pago": "CONTRAENTREGA",
    })
    assert respuesta.status_code == 302
    assert not Pedido.objects.filter(cliente=cliente).exists()


@pytest.mark.django_db
def test_servicio_rechaza_precio_cero(servicio):
    servicio.precio = Decimal("0")
    with pytest.raises(ValidationError):
        servicio.full_clean()


@pytest.mark.django_db
@pytest.mark.parametrize("precio", ["-1", "0"])
def test_formulario_admin_servicio_rechaza_precio_no_positivo(servicio, precio):
    ModelForm = forms.modelform_factory(Servicio, fields="__all__")
    form = ModelForm(data={
        "nombre": servicio.nombre,
        "tipo": servicio.tipo,
        "descripcion": servicio.descripcion,
        "precio": precio,
        "duracion_minutos": servicio.duracion_minutos,
        "activo": "on",
    }, instance=servicio)

    assert not form.is_valid()
    assert "precio" in form.errors


@pytest.mark.django_db
@pytest.mark.parametrize("precio", [Decimal("-1"), Decimal("0")])
def test_base_de_datos_rechaza_precio_no_positivo_en_servicio(servicio, precio):
    with pytest.raises(IntegrityError), transaction.atomic():
        Servicio.objects.filter(pk=servicio.pk).update(precio=precio)
