import uuid

from django.db import migrations, models


def poblar_claves(apps, schema_editor):
    Pedido = apps.get_model("app_pedidos", "Pedido")
    alias = schema_editor.connection.alias
    for pedido in Pedido.objects.using(alias).filter(clave_idempotencia__isnull=True).iterator():
        Pedido.objects.using(alias).filter(pk=pedido.pk).update(clave_idempotencia=uuid.uuid4())


class Migration(migrations.Migration):
    dependencies = [("app_pedidos", "0002_cuenta_demo_con_historial")]

    operations = [
        migrations.AddField(
            model_name="pedido",
            name="clave_idempotencia",
            field=models.UUIDField(null=True, editable=False),
        ),
        migrations.RunPython(poblar_claves, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="pedido",
            name="clave_idempotencia",
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
        ),
    ]
