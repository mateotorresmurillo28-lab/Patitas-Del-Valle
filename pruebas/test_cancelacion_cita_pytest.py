import pytest
from django.urls import reverse

from app_agenda.models import Cita
from conftest import proxima_fecha


@pytest.mark.django_db
def test_cancelar_cita_cambia_estado(cliente_con_sesion, servicio, mascota):
    cita = Cita.objects.create(cliente=mascota.propietario, mascota=mascota, servicio=servicio, fecha_hora=proxima_fecha(1, 10, 0))
    respuesta = cliente_con_sesion.post(reverse("cancelar_cita", args=[cita.id]))
    cita.refresh_from_db()
    assert respuesta.status_code == 302
    assert cita.estado == "CANCELADA"
