# Patitas del Valle

Tienda web en Django para consultar productos y servicios para mascotas, gestionar cuentas, mascotas, citas y pedidos.

## Tecnologías y aplicaciones

- Python 3.14 y Django 5.2.
- SQLite para desarrollo; PostgreSQL mediante `DATABASE_URL` en despliegues compatibles.
- `app_usuarios`: registro, perfiles, mascotas y roles.
- `app_catalogo`: categorías, productos e inventario, y servicios.
- `app_pedidos`: carrito de sesión, pedidos, detalle histórico e inventario.
- `app_agenda`: solicitud y cancelación de citas.
- Plantillas Django, CSS y JavaScript en `templates/` y `static/`.

## Instalación local

En Windows PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

El repositorio incluye un `venv/` local que no se debe copiar a otros equipos. Crea un entorno nuevo con los pasos anteriores.

## Configuración

La configuración local usa SQLite en `db.sqlite3` y `DEBUG=True` por defecto. Para despliegue, define como mínimo:

```text
SECRET_KEY=<clave secreta larga y aleatoria>
DEBUG=False
ALLOWED_HOSTS=midominio.com,www.midominio.com
DATABASE_URL=postgres://usuario:clave@host:5432/base
RENDER_EXTERNAL_HOSTNAME=<dominio, si se despliega en Render>
SECURE_HSTS_SECONDS=3600
```

No publiques estas variables ni el archivo `.env`. En producción, configura HTTPS en el proveedor de despliegue; Django redirige a HTTPS, habilita HSTS por una hora y marca las cookies como seguras cuando `DEBUG=False`. Aumenta `SECURE_HSTS_SECONDS` solo después de verificar HTTPS en el dominio.

## Activacion de cuentas por correo

El registro crea la cuenta como inactiva y envia un enlace firmado al correo indicado. En desarrollo, el backend de consola muestra el mensaje y el enlace en la terminal. Al abrir el enlace, la cuenta se activa y la persona llega a la página de inicio.

El registro envia un enlace de activacion firmado mediante Gmail SMTP. Activa la verificacion en dos pasos en la cuenta de Google y genera una contraseña de aplicación. Configura estas variables en Render:

```text
GMAIL_EMAIL=<cuenta de Gmail remitente>
GMAIL_APP_PASSWORD=<contraseña de aplicación de 16 caracteres>
```

La contraseña de aplicación se guarda como variable secreta; no la escribas en el código ni la subas a GitHub. El remitente será la cuenta GMAIL_EMAIL. Si Gmail rechaza el envío, el alta se revierte y puede intentarse de nuevo al corregir la configuración. En desarrollo sin credenciales, Django muestra el enlace en la terminal y no envía correo real.

## Base de datos y servidor

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

El sitio queda disponible en `http://127.0.0.1:8000/`; el administrador, en `/admin/`. Las migraciones conservan el historial y los datos existentes. Las migraciones iniciales de catálogo y la cuenta demo se ejecutan al instalar desde cero.

Para preparar estáticos de producción:

```powershell
python manage.py collectstatic --noinput
```

## Pruebas y verificaciones

```powershell
python -m pytest
python manage.py check
python manage.py makemigrations --check --dry-run
```

## Cambios de confiabilidad

- El registro valida los campos requeridos en el servidor, confirma el correo y evita duplicados por diferencias de mayúsculas.
- Los productos y servicios rechazan precios nulos o negativos tanto en formularios como en la base de datos.
- El carrito descarta cantidades manipuladas y el pedido vuelve a validar inventario y precios dentro de una transacción.
- Cada confirmación de compra lleva una clave única para evitar pedidos duplicados; los detalles conservan el precio de compra.
- Los pedidos no se pueden crear vacíos desde el administrador y cancelar un pedido devuelve las unidades reservadas al inventario.
- Las citas verifican que la mascota pertenezca al cliente, el servicio siga activo, no se cruce con otra cita y no exceda el horario de atención.
