from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota
from .models import Cita

HORA_APERTURA = 8
HORA_CIERRE = 17
DIA_CERRADO = 6
ANTICIPACION_HORAS = 1
ANTICIPACION_MAX_DIAS = 60


def validar_cita(servicio, mascota, fecha_texto):
    errores = []
    if mascota is None:
        errores.append("Seleccione una de sus mascotas.")
    try:
        naive = datetime.strptime(fecha_texto, "%Y-%m-%dT%H:%M")
    except (TypeError, ValueError):
        errores.append("Indique una fecha y hora válidas.")
        return None, errores
    fecha_hora = timezone.make_aware(naive, timezone.get_current_timezone())
    ahora = timezone.localtime()
    if fecha_hora < ahora + timedelta(hours=ANTICIPACION_HORAS):
        errores.append("La cita debe programarse con al menos una hora de anticipación.")
    if fecha_hora > ahora + timedelta(days=ANTICIPACION_MAX_DIAS):
        errores.append("Solo se puede agendar con máximo 60 días de anticipación.")
    if fecha_hora.weekday() == DIA_CERRADO:
        errores.append("No atendemos los domingos. Elija de lunes a sábado.")
    if not (HORA_APERTURA <= fecha_hora.hour < HORA_CIERRE):
        errores.append("El horario de atención es de 8:00 a.m. a 5:00 p.m.")
    if servicio is not None and fecha_hora.hour * 60 + fecha_hora.minute + servicio.duracion_minutos > HORA_CIERRE * 60:
        errores.append("La duracion del servicio debe terminar antes del cierre.")
    if fecha_hora.minute not in (0, 30):
        errores.append("Las citas se programan en punto o y media (por ejemplo 9:00 o 9:30).")
    if servicio is not None and Cita.objects.filter(servicio=servicio, fecha_hora__gt=fecha_hora - timedelta(minutes=servicio.duracion_minutos), fecha_hora__lt=fecha_hora + timedelta(minutes=servicio.duracion_minutos)).exclude(estado="CANCELADA").exists():
        errores.append("Ese horario ya está reservado para este servicio. Elija otro.")
    return (None if errores else fecha_hora), errores


@login_required
def agendar(request, servicio_id):
    servicio = get_object_or_404(Servicio, id=servicio_id, activo=True)
    mascotas = Mascota.objects.filter(propietario=request.user)
    if not mascotas.exists():
        messages.warning(request, "Para agendar un servicio primero registre a su mascota.")
        return redirect("nueva_mascota")
    errores = []
    datos = {"mascota": "", "fecha": "", "hora": "", "observaciones": ""}
    if request.method == "POST":
        datos = {
            "mascota": request.POST.get("mascota", ""),
            "fecha": request.POST.get("fecha", "").strip(),
            "hora": request.POST.get("hora", "").strip(),
            "observaciones": request.POST.get("observaciones", "").strip(),
        }
        fecha_hora_texto = f"{datos['fecha']}T{datos['hora']}"
        if len(datos["observaciones"]) > 200:
            errores.append("Las observaciones no pueden superar los 200 caracteres.")
        mascota = mascotas.filter(id=datos["mascota"]).first() if datos["mascota"].isdigit() else None
        fecha_hora, errores_fecha = validar_cita(servicio, mascota, fecha_hora_texto)
        errores.extend(errores_fecha)
        if not errores:
            try:
                with transaction.atomic():
                    servicio_bloqueado = Servicio.objects.select_for_update().get(pk=servicio.pk, activo=True)
                    _, errores_actuales = validar_cita(servicio_bloqueado, mascota, fecha_hora_texto)
                    if errores_actuales:
                        errores.extend(errores_actuales)
                    else:
                        Cita.objects.create(cliente=request.user, mascota=mascota, servicio=servicio_bloqueado, fecha_hora=fecha_hora, observaciones=datos["observaciones"])
            except IntegrityError:
                errores.append("Ese horario acaba de reservarse. Elija otro.")
            except Servicio.DoesNotExist:
                errores.append("El servicio dejo de estar disponible. Vuelva al catalogo de servicios.")
            else:
                if not errores:
                    messages.success(request, "Su cita fue solicitada. Le confirmaremos pronto.")
                    return redirect("mis_citas")
    return render(request, "app_agenda/agendar.html", {"servicio": servicio, "mascotas": mascotas, "datos": datos, "errores": errores})


@login_required
def mis_citas(request):
    citas = Cita.objects.filter(cliente=request.user).select_related("servicio", "mascota")
    return render(request, "app_agenda/mis_citas.html", {"citas": citas})


@login_required
@require_POST
def cancelar_cita(request, id):
    cita = get_object_or_404(Cita, id=id, cliente=request.user)
    if cita.estado in ("SOLICITADA", "CONFIRMADA"):
        cita.estado = "CANCELADA"
        cita.save(update_fields=["estado"])
        messages.info(request, "La cita fue cancelada.")
    else:
        messages.error(request, "Esta cita ya no se puede cancelar.")
    return redirect("mis_citas")
