from datetime import datetime

import pytest
from django.urls import reverse
from django.utils import timezone

from app_agenda.models import Cita
from app_agenda.views import validar_cita
from conftest import proxima_fecha


@pytest.mark.django_db
def test_agenda_acepta_proxima_fecha_valida(servicio, mascota):
    fecha = proxima_fecha(1, 10, 0).strftime("%Y-%m-%dT%H:%M")
    valor, errores = validar_cita(servicio, mascota, fecha)
    assert valor is not None
    assert errores == []


@pytest.mark.django_db
@pytest.mark.parametrize("fecha", [
    proxima_fecha(6, 10, 0).strftime("%Y-%m-%dT%H:%M"),
    proxima_fecha(1, 7, 30).strftime("%Y-%m-%dT%H:%M"),
    proxima_fecha(1, 17, 0).strftime("%Y-%m-%dT%H:%M"),
    proxima_fecha(1, 10, 15).strftime("%Y-%m-%dT%H:%M"),
    "fecha-invalida",
], ids=["domingo", "antes-de-abrir", "hora-de-cierre", "minutos-invalidos", "formato-invalido"])
def test_agenda_rechaza_fecha_invalida(servicio, mascota, fecha):
    _, errores = validar_cita(servicio, mascota, fecha)
    assert errores


@pytest.mark.django_db
def test_agenda_requiere_mascota(servicio):
    _, errores = validar_cita(servicio, None, proxima_fecha(1, 10, 0).strftime("%Y-%m-%dT%H:%M"))
    assert any("mascota" in error.lower() for error in errores)


@pytest.mark.django_db
def test_cita_integracion_crea_solicitud(cliente_con_sesion, servicio, mascota):
    fecha = proxima_fecha(1, 10, 0).strftime("%Y-%m-%dT%H:%M")
    respuesta = cliente_con_sesion.post(reverse("agendar", args=[servicio.id]), {"mascota": mascota.id, "fecha_hora": fecha})
    assert respuesta.status_code == 302
    assert Cita.objects.filter(cliente=mascota.propietario, estado="SOLICITADA").exists()
