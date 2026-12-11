from datetime import timedelta

from django.contrib.auth.hashers import make_password
from django.db import migrations
from django.utils import timezone


def crear_historial_demo(apps, schema_editor):
    alias = schema_editor.connection.alias
    User = apps.get_model("auth", "User")
    Group = apps.get_model("auth", "Group")
    Perfil = apps.get_model("app_usuarios", "Perfil")
    Mascota = apps.get_model("app_usuarios", "Mascota")
    Categoria = apps.get_model("app_catalogo", "Categoria")
    Producto = apps.get_model("app_catalogo", "Producto")
    Servicio = apps.get_model("app_catalogo", "Servicio")
    Pedido = apps.get_model("app_pedidos", "Pedido")
    DetallePedido = apps.get_model("app_pedidos", "DetallePedido")
    Cita = apps.get_model("app_agenda", "Cita")

    usuario, _ = User.objects.using(alias).get_or_create(
        username="cliente_demo",
        defaults={
            "first_name": "Ana",
            "last_name": "Demo",
            "email": "ana.demo@correo.example",
            "password": make_password("PatitasDemo2026!"),
            "is_active": True,
            "is_staff": False,
            "is_superuser": False,
        },
    )
    grupo, _ = Group.objects.using(alias).get_or_create(name="Cliente")
    usuario.groups.add(grupo)
    Perfil.objects.using(alias).get_or_create(
        usuario_id=usuario.pk,
        defaults={"telefono": "3005550198", "direccion": "Calle de Prueba 123", "barrio": "Barrio Demo"},
    )

    mascota, _ = Mascota.objects.using(alias).get_or_create(
        propietario_id=usuario.pk, nombre="Luna Demo",
        defaults={"especie": "GATO", "raza": "Criolla", "edad_anios": 3},
    )
    otro_gato, _ = Mascota.objects.using(alias).get_or_create(
        propietario_id=usuario.pk, nombre="Toby Demo",
        defaults={"especie": "PERRO", "raza": "Mestizo", "edad_anios": 4},
    )

    productos = list(Producto.objects.using(alias).filter(disponible=True).order_by("id")[:3])
    if productos:
        estados = ["ENVIADO", "ENTREGADO", "PENDIENTE"]
        dias = [5, 18, 1]
        for indice, producto in enumerate(productos):
            cantidad = 1 if indice == 0 else 2
            pedido = Pedido.objects.using(alias).create(
                cliente_id=usuario.pk,
                estado=estados[indice],
                metodo_pago="CONTRAENTREGA",
                direccion_entrega="Calle de Prueba 123",
                notas="Pedido de muestra para explorar el sitio.",
                total=producto.precio * cantidad,
            )
            DetallePedido.objects.using(alias).create(
                pedido_id=pedido.pk,
                producto_id=producto.pk,
                nombre_producto=producto.nombre,
                precio_unitario=producto.precio,
                cantidad=cantidad,
            )
            Pedido.objects.using(alias).filter(pk=pedido.pk).update(
                creado_en=timezone.now() - timedelta(days=dias[indice])
            )

    servicios = list(Servicio.objects.using(alias).filter(activo=True).order_by("id")[:3])
    if servicios:
        ahora = timezone.localtime(timezone.now())
        proxima = (ahora + timedelta(days=2)).replace(hour=10, minute=0, second=0, microsecond=0)
        while proxima.weekday() == 6:
            proxima += timedelta(days=1)
        anterior = (ahora - timedelta(days=10)).replace(hour=9, minute=0, second=0, microsecond=0)
        while anterior.weekday() == 6:
            anterior -= timedelta(days=1)

        Cita.objects.using(alias).create(
            cliente_id=usuario.pk, mascota_id=mascota.pk, servicio_id=servicios[0].pk,
            fecha_hora=anterior, estado="REALIZADA", observaciones="Cita de ejemplo ya realizada.",
        )
        Cita.objects.using(alias).create(
            cliente_id=usuario.pk, mascota_id=otro_gato.pk, servicio_id=servicios[1].pk,
            fecha_hora=proxima, estado="CONFIRMADA", observaciones="Cita de ejemplo confirmada.",
        )
        segunda_fecha = proxima + timedelta(days=7)
        while segunda_fecha.weekday() == 6:
            segunda_fecha += timedelta(days=1)
        Cita.objects.using(alias).create(
            cliente_id=usuario.pk, mascota_id=mascota.pk, servicio_id=servicios[2].pk,
            fecha_hora=segunda_fecha, estado="SOLICITADA", observaciones="Solicitud de ejemplo.",
        )


class Migration(migrations.Migration):
    dependencies = [
        ("app_agenda", "0001_initial"),
        ("app_catalogo", "0002_catalogo_inicial"),
        ("app_pedidos", "0001_initial"),
        ("app_usuarios", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [migrations.RunPython(crear_historial_demo, migrations.RunPython.noop)]
