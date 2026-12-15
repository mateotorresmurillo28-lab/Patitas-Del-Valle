from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Perfil(models.Model):
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil")
    telefono = models.CharField(max_length=15, blank=True, verbose_name="Teléfono")
    direccion = models.CharField(max_length=200, blank=True, verbose_name="Dirección")
    barrio = models.CharField(max_length=80, blank=True)

    def __str__(self):
        return f"Perfil de {self.usuario.username}"


class Mascota(models.Model):
    ESPECIES = [("PERRO", "Perro"), ("GATO", "Gato"), ("OTRA", "Otra")]
    propietario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mascotas")
    nombre = models.CharField(max_length=60)
    especie = models.CharField(max_length=5, choices=ESPECIES, default="PERRO")
    raza = models.CharField(max_length=60, blank=True)
    edad_anios = models.PositiveSmallIntegerField(
        default=1,
        validators=[MaxValueValidator(40, message="La edad no puede superar los 40 años.")],
        verbose_name="Edad (años)",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(edad_anios__lte=40), name="mascota_edad_maxima_40"),
        ]

    def __str__(self):
        return f"{self.nombre} ({self.get_especie_display()})"


class RegistroPendiente(models.Model):
    """Datos temporales de registro; no crean una cuenta antes del OTP válido."""
    username = models.CharField(max_length=150, unique=True)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    email = models.EmailField(max_length=254, unique=True)
    password_hash = models.CharField(max_length=128)
    telefono = models.CharField(max_length=15)
    direccion = models.CharField(max_length=200)
    barrio = models.CharField(max_length=80)
    codigo_hash = models.CharField(max_length=128)
    creado = models.DateTimeField(default=timezone.now)
    expira = models.DateTimeField()
    intentos = models.PositiveSmallIntegerField(default=0)

    def __str__(self):
        return f"Registro pendiente para {self.email}"
