import pytest
from django.contrib.auth.models import Group
from django.urls import reverse

from app_usuarios.permisos import crear_roles, es_administrador


@pytest.mark.django_db
def test_es_administrador_reconoce_cliente_superusuario_y_grupo(cliente, django_user_model):
    cliente_group, admin_group = crear_roles()
    cliente.groups.add(cliente_group)
    superusuario = django_user_model.objects.create_superuser("root_prueba", "root@correo.example", "ClaveSegura#2026")
    administrador = django_user_model.objects.create_user("admin_prueba", password="ClaveSegura#2026")
    administrador.groups.add(admin_group)
    assert not es_administrador(cliente)
    assert es_administrador(superusuario)
    assert es_administrador(administrador)


@pytest.mark.django_db
def test_inicializar_rechaza_cliente_y_admin_puede_acceder(cliente, django_user_model):
    cliente_group, admin_group = crear_roles()
    cliente.groups.add(cliente_group)
    admin_user = django_user_model.objects.create_user("admin_prueba", password="ClaveSegura#2026")
    admin_user.groups.add(admin_group)
    from django.test import Client
    client_cliente, admin_client = Client(), Client()
    client_cliente.force_login(cliente)
    admin_client.force_login(admin_user)
    assert client_cliente.get(reverse("inicializar")).url == reverse("inicio")
    assert admin_client.get(reverse("inicializar")).status_code == 302


@pytest.mark.django_db
def test_ruta_admin_pide_autenticacion(client):
    respuesta = client.get("/admin/", follow=False)
    assert respuesta.status_code == 302
    assert "/admin/login/" in respuesta.url


@pytest.mark.django_db
def test_superusuario_puede_abrir_panel_admin(admin_client, django_user_model):
    superusuario = django_user_model.objects.create_superuser(
        username="root_panel", email="root.panel@correo.example", password="ClaveSegura#2026"
    )
    admin_client.force_login(superusuario)
    assert admin_client.get("/admin/").status_code == 200
