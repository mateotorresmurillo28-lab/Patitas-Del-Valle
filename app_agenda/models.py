from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota


class Cita(models.Model):
    ESTADOS = [("SOLICITADA", "Solicitada"), ("CONFIRMADA", "Confirmada"), ("REALIZADA", "Realizada"), ("CANCELADA", "Cancelada")]
    cliente = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="citas")
    mascota = models.ForeignKey(Mascota, on_delete=models.CASCADE)
    servicio = models.ForeignKey(Servicio, on_delete=models.PROTECT)
    fecha_hora = models.DateTimeField(verbose_name="Fecha y hora")
    estado = models.CharField(max_length=10, choices=ESTADOS, default="SOLICITADA")
    observaciones = models.CharField(max_length=200, blank=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha_hora"]
        constraints = [models.UniqueConstraint(
            fields=["servicio", "fecha_hora"],
            condition=Q(estado__in=["SOLICITADA", "CONFIRMADA", "REALIZADA"]),
            name="cita_servicio_horario_activo_unico",
        )]

    def clean(self):
        if self.mascota_id and self.cliente_id and self.mascota.propietario_id != self.cliente_id:
            raise ValidationError({"mascota": "La mascota debe pertenecer al cliente de la cita."})
        if self.servicio_id and not self.servicio.activo:
            raise ValidationError({"servicio": "No se pueden reservar servicios inactivos."})
        if self.observaciones and len(self.observaciones) > 200:
            raise ValidationError({"observaciones": "Use máximo 200 caracteres."})
        if self.fecha_hora and self.servicio_id:
            hora_local = timezone.localtime(self.fecha_hora)
            minutos = hora_local.hour * 60 + hora_local.minute
            if hora_local.weekday() == 6 or minutos < 480 or minutos >= 1020 or minutos + self.servicio.duracion_minutos > 1020 or hora_local.minute not in (0, 30):
                raise ValidationError({"fecha_hora": "La fecha debe respetar los días y horarios de atención."})
            if self.estado != "CANCELADA":
                ahora = timezone.now()
                if self.estado in ("SOLICITADA", "CONFIRMADA") and (self.fecha_hora < ahora + timedelta(hours=1) or self.fecha_hora > ahora + timedelta(days=60)):
                    raise ValidationError({"fecha_hora": "La cita debe programarse entre una hora y 60 días de anticipación."})
                inicio = self.fecha_hora - timedelta(minutes=self.servicio.duracion_minutos)
                fin = self.fecha_hora + timedelta(minutes=self.servicio.duracion_minutos)
                citas = Cita.objects.filter(servicio_id=self.servicio_id, fecha_hora__gt=inicio, fecha_hora__lt=fin).exclude(estado="CANCELADA")
                if self.pk:
                    citas = citas.exclude(pk=self.pk)
                if citas.exists():
                    raise ValidationError({"fecha_hora": "El horario se cruza con otra cita del servicio."})

    def __str__(self):
        return f"{self.servicio.nombre} - {self.mascota.nombre} - {self.fecha_hora:%d/%m/%Y %H:%M}"
