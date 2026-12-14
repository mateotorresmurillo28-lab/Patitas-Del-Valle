from django.contrib import admin
from django import forms
from django.core.exceptions import ValidationError
from .models import Cita


class CitaAdminForm(forms.ModelForm):
    class Meta:
        model = Cita
        fields = "__all__"

    def clean_estado(self):
        nuevo = self.cleaned_data["estado"]
        if not self.instance.pk:
            return nuevo
        anterior = Cita.objects.get(pk=self.instance.pk).estado
        transiciones = {
            "SOLICITADA": {"CONFIRMADA", "CANCELADA"},
            "CONFIRMADA": {"REALIZADA", "CANCELADA"},
            "REALIZADA": set(),
            "CANCELADA": set(),
        }
        if nuevo != anterior and nuevo not in transiciones[anterior]:
            raise ValidationError("El cambio de estado no está permitido.")
        return nuevo

@admin.register(Cita)
class CitaAdmin(admin.ModelAdmin):
    form = CitaAdminForm
    list_display = ("servicio", "mascota", "cliente", "fecha_hora", "estado", "observaciones")
    list_filter = ("estado", "servicio__tipo", "fecha_hora")
    search_fields = ("mascota__nombre", "cliente__username", "cliente__email", "servicio__nombre")
    list_select_related = ("servicio", "mascota", "cliente")
