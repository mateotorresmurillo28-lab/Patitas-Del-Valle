from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("app_usuarios", "0002_email_unico_case_insensitive")]

    operations = [
        migrations.RunSQL(
            sql="CREATE UNIQUE INDEX IF NOT EXISTS usuario_username_unico_ci ON auth_user (LOWER(username))",
            reverse_sql="DROP INDEX IF EXISTS usuario_username_unico_ci",
        ),
    ]
