import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_regresion_carrito_rechaza_get_para_evitar_cambios_por_enlace(cliente_con_sesion, producto):
    """Una URL pegada en el navegador no debe agregar inventario al carrito."""
    respuesta = cliente_con_sesion.get(reverse("agregar_al_carrito", args=[producto.id]))
    assert respuesta.status_code == 405
    assert cliente_con_sesion.session.get("carrito", {}) == {}
