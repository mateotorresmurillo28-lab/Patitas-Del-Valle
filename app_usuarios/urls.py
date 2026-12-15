from django.urls import path
from . import views

urlpatterns = [
    path("registro/", views.registro, name="registro"),
    path("registro/verificar-codigo/", views.verificar_codigo, name="verificar_codigo"),
    path("registro/reenviar-codigo/", views.reenviar_codigo, name="reenviar_codigo"),
    path("activar/<uidb64>/<token>/", views.activar_cuenta, name="activar_cuenta"),
    path("login/", views.iniciar_sesion, name="login"),
    path("logout/", views.cerrar_sesion, name="logout"),
    path("perfil/", views.perfil, name="perfil"),
    path("mascotas/nueva/", views.nueva_mascota, name="nueva_mascota"),
]
