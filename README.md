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

## Registro de cuentas

El registro conserva todos sus campos, incluidos correo y confirmacion de correo. El servidor comprueba el formato y que ambos correos coincidan. Al completar el formulario, la cuenta queda activa inmediatamente y la persona puede iniciar sesion con su usuario y contrasena. El registro no envia correo ni requiere configuracion de Resend.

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
