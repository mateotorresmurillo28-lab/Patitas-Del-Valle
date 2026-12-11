# Despliegue de Patitas del Valle

El proyecto queda preparado para ejecutarse localmente con SQLite y, en Render, con PostgreSQL de Neon.

## Requisitos previos

1. Cree cuentas propias de GitHub, Neon y Render. No incluya contraseñas ni cadenas de conexión en el repositorio.
2. Cree una base PostgreSQL en Neon y copie su URL de conexión directa (sin `-pooler` y con SSL) en un lugar privado.
3. Inicialice un repositorio Git en esta carpeta y súbalo a GitHub. Este directorio aún no tiene Git inicializado.

## Preparación y revisión

Instale dependencias con `pip install -r requirements.txt`. Ejecute `python revisar_despliegue.py` para revisar los archivos requeridos. El archivo `revision_despliegue.csv` se genera localmente y está ignorado por Git.

## Configurar Render

Cree un Web Service conectado al repositorio con:

- Build Command: `bash build.sh`
- Start Command: `python -m gunicorn pr_patitas.wsgi:application`
- Instance Type: Free (si sigue disponible en su cuenta y región)

Configure estas variables en el panel privado de Render:

| Variable | Valor |
| --- | --- |
| `DATABASE_URL` | URL completa de Neon; es secreta |
| `SECRET_KEY` | Clave aleatoria larga generada para producción |
| `DEBUG` | `False` |
| `WEB_CONCURRENCY` | `2` |
| `DJANGO_SUPERUSER_USERNAME` | Nombre elegido para el administrador |
| `DJANGO_SUPERUSER_EMAIL` | Correo del administrador |
| `DJANGO_SUPERUSER_PASSWORD` | Contraseña larga, exclusiva y secreta |

Render establece `RENDER_EXTERNAL_HOSTNAME` automáticamente. El script de construcción instala dependencias, recopila estáticos, aplica migraciones y trata de crear el administrador. Cambie la contraseña inicial luego de ingresar al panel.

Después del despliegue, abra `/`, `/admin/` y pruebe los formularios. Para generar evidencia HTTP ejecute `python verificar_sitio.py https://SU-SERVICIO.onrender.com`; el CSV generado también se ignora por Git.

## Límites del alojamiento gratuito

Neon guarda los datos; los archivos subidos al disco de Render pueden desaparecer al reiniciar o redesplegar. Mantenga copias de seguridad y use almacenamiento externo si necesita conservar imágenes. Confirme los límites y condiciones actuales de cada servicio antes de publicar.
