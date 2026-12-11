import pytest
from django.urls import reverse

from app_usuarios.models import Mascota


@pytest.mark.django_db
def test_mascota_rechaza_edad_no_numerica(cliente_con_sesion, cliente):
    respuesta = cliente_con_sesion.post(reverse("nueva_mascota"), {"nombre": "Luna", "especie": "GATO", "edad_anios": "abc"})
    assert respuesta.status_code == 200
    assert Mascota.objects.filter(propietario=cliente).count() == 0
