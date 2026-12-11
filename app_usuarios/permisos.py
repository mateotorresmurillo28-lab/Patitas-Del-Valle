from functools import wraps

from django.contrib import messages
from django.contrib.auth.models import Group, Permission
from django.shortcuts import redirect

ROL_CLIENTE = "Cliente"
ROL_ADMINISTRADOR = "Administrador"


def crear_roles():
    cliente, _ = Group.objects.get_or_create(name=ROL_CLIENTE)
    administrador, _ = Group.objects.get_or_create(name=ROL_ADMINISTRADOR)
    permisos = Permission.objects.filter(content_type__app_label__in=["app_usuarios", "app_catalogo", "app_pedidos", "app_agenda"])
    administrador.permissions.set(permisos)
    return cliente, administrador


def es_administrador(usuario):
    return bool(usuario.is_authenticated and (usuario.is_superuser or usuario.groups.filter(name=ROL_ADMINISTRADOR).exists()))


def solo_administradores(vista):
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not es_administrador(request.user):
            messages.error(request, "Esta sección es solo para administradores.")
            return redirect("inicio")
        return vista(request, *args, **kwargs)
    return envoltura
