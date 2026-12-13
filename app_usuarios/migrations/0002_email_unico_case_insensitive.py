from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("app_usuarios", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunSQL(
            sql="CREATE UNIQUE INDEX IF NOT EXISTS usuario_email_unico_ci ON auth_user (LOWER(email)) WHERE email <> ''",
            reverse_sql="DROP INDEX IF EXISTS usuario_email_unico_ci",
        ),
    ]
