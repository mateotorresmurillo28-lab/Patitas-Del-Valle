from datetime import datetime

import pytest
from django.urls import reverse
from django.utils import timezone

from app_agenda.models import Cita
from app_agenda.views import validar_cita
from conftest import proxima_fecha


@pytest.mark.django_db
def test_agenda_acepta_proxima_fecha_valida(servicio, mascota):
    fecha = proxima_fecha(1, 10, 15).strftime("%Y-%m-%dT%H:%M")
    valor, errores = validar_cita(servicio, mascota, fecha)
    assert valor is not None
    assert errores == []


@pytest.mark.django_db
@pytest.mark.parametrize("fecha", [
    proxima_fecha(6, 10, 0).strftime("%Y-%m-%dT%H:%M"),
    proxima_fecha(1, 7, 30).strftime("%Y-%m-%dT%H:%M"),
    proxima_fecha(1, 17, 0).strftime("%Y-%m-%dT%H:%M"),
    "fecha-invalida",
], ids=["domingo", "antes-de-abrir", "hora-de-cierre", "formato-invalido"])
def test_agenda_rechaza_fecha_invalida(servicio, mascota, fecha):
    _, errores = validar_cita(servicio, mascota, fecha)
    assert errores


@pytest.mark.django_db
def test_agenda_requiere_mascota(servicio):
    _, errores = validar_cita(servicio, None, proxima_fecha(1, 10, 0).strftime("%Y-%m-%dT%H:%M"))
    assert any("mascota" in error.lower() for error in errores)


@pytest.mark.django_db
def test_agendar_agrega_servicio_a_la_bolsa_sin_reservar_hasta_compra(cliente_con_sesion, servicio, mascota):
    fecha_hora = proxima_fecha(1, 10, 0)
    respuesta = cliente_con_sesion.post(reverse("agendar", args=[servicio.id]), {
        "mascota": mascota.id,
        "fecha": fecha_hora.strftime("%Y-%m-%d"),
        "hora": fecha_hora.strftime("%H:%M"),
    })
    assert respuesta.status_code == 302
    assert respuesta.url == reverse("ver_carrito")
    assert len(cliente_con_sesion.session["carrito_servicios"]) == 1
    assert not Cita.objects.filter(cliente=mascota.propietario, estado="SOLICITADA").exists()


@pytest.mark.django_db
def test_cita_requiere_fecha_y_hora_separadas(cliente_con_sesion, servicio, mascota):
    respuesta = cliente_con_sesion.post(reverse("agendar", args=[servicio.id]), {
        "mascota": mascota.id,
        "fecha": proxima_fecha(1, 10, 0).strftime("%Y-%m-%d"),
        "hora": "",
    })

    assert respuesta.status_code == 200
    assert respuesta.context["errores"]
    assert not Cita.objects.filter(cliente=mascota.propietario, estado="SOLICITADA").exists()
