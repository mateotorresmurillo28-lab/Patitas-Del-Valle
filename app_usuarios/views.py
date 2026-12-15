import logging
import secrets
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import timezone
from django.views.decorators.http import require_POST

from .correos import ErrorEnvioActivacion, enviar_codigo_verificacion, enviar_correo_activacion
from .models import Mascota, Perfil, RegistroPendiente
from .permisos import crear_roles

CAMPOS_REGISTRO = ("username", "first_name", "last_name", "email", "telefono", "direccion", "barrio")
logger = logging.getLogger(__name__)
TIEMPO_CODIGO = timedelta(minutes=10)
ESPERA_REENVIO = timedelta(seconds=60)
MAX_INTENTOS_CODIGO = 5


def validar_registro(datos, password, password2, email2=None):
    errores = []
    username = datos.get("username", "").strip()
    nombre = datos.get("first_name", "").strip()
    correo = datos.get("email", "").strip()
    apellido = datos.get("last_name", "").strip()
    direccion = datos.get("direccion", "").strip()
    barrio = datos.get("barrio", "").strip()
    telefono = datos.get("telefono", "").strip()
    User = get_user_model()
    if not username:
        errores.append("El nombre de usuario es obligatorio.")
    elif len(username) > 150:
        errores.append("El nombre de usuario no puede superar los 150 caracteres.")
    elif User.objects.filter(username__iexact=username).exists():
        errores.append("Ese nombre de usuario ya está en uso.")
    if not nombre:
        errores.append("El nombre es obligatorio.")
    elif len(nombre) < 2:
        errores.append("El nombre debe tener al menos 2 letras.")
    if not apellido:
        errores.append("El apellido es obligatorio.")
    if not correo:
        errores.append("El correo electrónico es obligatorio.")
    try:
        validate_email(correo)
    except ValidationError:
        errores.append("El correo electrónico no es válido.")
    if email2 is not None and correo != email2.strip():
        errores.append("Los correos electrónicos no coinciden.")
    if correo and User.objects.filter(email__iexact=correo).exists():
        errores.append("Ya existe una cuenta con ese correo electrónico.")
    if correo and RegistroPendiente.objects.filter(email__iexact=correo, expira__gt=timezone.now()).exists():
        errores.append("Ya hay una verificación pendiente para este correo. Continúa en la pantalla de código.")
    if username and RegistroPendiente.objects.filter(username__iexact=username, expira__gt=timezone.now()).exists():
        errores.append("Ya hay una verificación pendiente para este usuario.")
    if len(correo) > 254:
        errores.append("El correo no puede superar 254 caracteres.")
    if barrio and len(barrio) > 80:
        errores.append("El barrio no puede superar 80 caracteres.")
    if direccion and len(direccion) > 200:
        errores.append("La direccion no puede superar 200 caracteres.")
    if not telefono:
        errores.append("El teléfono es obligatorio.")
    elif not (telefono.isascii() and telefono.isdigit() and 7 <= len(telefono) <= 15):
        errores.append("El teléfono debe contener solo números.")
    if not barrio:
        errores.append("El barrio es obligatorio.")
    if not direccion:
        errores.append("La dirección es obligatoria.")
    if len(username) > 150 or len(nombre) > 150 or len(apellido) > 150:
        errores.append("Revisa la longitud de los campos de nombre y usuario.")
    if not password:
        errores.append("La contraseña es obligatoria.")
    elif not password.strip():
        errores.append("La contraseña no puede contener solo espacios.")
    if not password2:
        errores.append("Confirma tu contraseña.")
    if password != password2:
        errores.append("Las contraseñas no coinciden.")
    else:
        try:
            validate_password(password)
        except ValidationError as error:
            errores.extend(error.messages)
    return errores


def registro(request):
    if request.user.is_authenticated:
        return redirect("inicio")
    ahora = timezone.now()
    RegistroPendiente.objects.filter(expira__lte=ahora).delete()
    pendiente_id = request.session.get("registro_pendiente_id")
    if request.method == "GET" and pendiente_id and RegistroPendiente.objects.filter(pk=pendiente_id).exists():
        return redirect("verificar_codigo")
    errores, datos = [], {}
    if request.method == "POST":
        datos = {campo: request.POST.get(campo, "").strip() for campo in CAMPOS_REGISTRO}
        password = request.POST.get("password", "")
        email2 = request.POST.get("email2", "").strip()
        datos["email2"] = email2
        errores = validar_registro(datos, password, request.POST.get("password2", ""), email2)
        if not errores:
            try:
                with transaction.atomic():
                    codigo = f"{secrets.randbelow(1_000_000):06d}"
                    pendiente = RegistroPendiente.objects.create(
                        username=datos["username"], first_name=datos["first_name"],
                        last_name=datos["last_name"], email=datos["email"],
                        password_hash=make_password(password), telefono=datos["telefono"],
                        direccion=datos["direccion"], barrio=datos["barrio"],
                        codigo_hash=make_password(codigo), creado=ahora,
                        expira=ahora + TIEMPO_CODIGO,
                    )
                    enviar_codigo_verificacion(datos["email"], datos["first_name"], codigo)
            except IntegrityError:
                errores.append("Ya existe una solicitud de registro con ese usuario o correo. Verifica el código pendiente.")
            except ErrorEnvioActivacion:
                logger.exception("No se pudo enviar un código de verificación.")
                errores.append("No pudimos enviar el código. Revisa la configuración de correo o inténtalo más tarde.")
            else:
                request.session["registro_pendiente_id"] = pendiente.pk
                messages.success(request, "Enviamos un código de seis dígitos a tu correo. Vence en 10 minutos.")
                return redirect("verificar_codigo")
    return render(request, "app_usuarios/registro.html", {"errores": errores, "datos": datos})


def verificar_codigo(request):
    pendiente_id = request.session.get("registro_pendiente_id")
    pendiente = RegistroPendiente.objects.filter(pk=pendiente_id).first() if pendiente_id else None
    if pendiente is None:
        request.session.pop("registro_pendiente_id", None)
        messages.error(request, "No hay un registro pendiente. Completa el formulario para comenzar.")
        return redirect("registro")

    error = None
    if request.method == "POST":
        codigo = request.POST.get("codigo", "").strip()
        if not (codigo.isascii() and codigo.isdigit() and len(codigo) == 6):
            error = "Ingresa el código de seis dígitos enviado a tu correo."
        else:
            with transaction.atomic():
                pendiente = RegistroPendiente.objects.select_for_update().filter(pk=pendiente.pk).first()
                if pendiente is None:
                    error = "La verificación ya no está disponible. Inicia el registro de nuevo."
                elif timezone.now() >= pendiente.expira:
                    error = "El código venció. Solicita uno nuevo."
                elif pendiente.intentos >= MAX_INTENTOS_CODIGO:
                    error = "Alcanzaste el máximo de intentos. Solicita un nuevo código."
                elif not check_password(codigo, pendiente.codigo_hash):
                    pendiente.intentos += 1
                    pendiente.save(update_fields=["intentos"])
                    error = "El código no es correcto. Revisa tu correo e inténtalo de nuevo."
                else:
                    User = get_user_model()
                    try:
                        with transaction.atomic():
                            usuario = User.objects.create_user(
                                username=pendiente.username, email=pendiente.email, password=None,
                                first_name=pendiente.first_name, last_name=pendiente.last_name,
                                is_active=True,
                            )
                            usuario.password = pendiente.password_hash
                            usuario.save(update_fields=["password"])
                            Perfil.objects.create(
                                usuario=usuario, telefono=pendiente.telefono,
                                direccion=pendiente.direccion, barrio=pendiente.barrio,
                            )
                            cliente, _ = crear_roles()
                            usuario.groups.add(cliente)
                    except IntegrityError:
                        error = "El usuario o correo ya fue registrado. Inicia sesión o usa otros datos."
                    else:
                        pendiente.delete()
                        request.session.pop("registro_pendiente_id", None)
                        messages.success(request, "Correo verificado y cuenta creada. Ya puedes iniciar sesión.")
                        return redirect("login")

    return render(request, "app_usuarios/verificar_codigo.html", {
        "email": pendiente.email if pendiente else "",
        "error": error,
        "puede_reenviar": bool(pendiente and timezone.now() >= pendiente.creado + ESPERA_REENVIO),
    })


def reenviar_codigo(request):
    if request.method != "POST":
        return redirect("verificar_codigo")
    pendiente_id = request.session.get("registro_pendiente_id")
    pendiente = RegistroPendiente.objects.filter(pk=pendiente_id).first() if pendiente_id else None
    if pendiente is None:
        messages.error(request, "No hay una verificación pendiente. Completa el registro de nuevo.")
        return redirect("registro")
    ahora = timezone.now()
    if ahora < pendiente.creado + ESPERA_REENVIO:
        messages.error(request, "Espera un minuto antes de solicitar otro código.")
        return redirect("verificar_codigo")
    codigo = f"{secrets.randbelow(1_000_000):06d}"
    try:
        enviar_codigo_verificacion(pendiente.email, pendiente.first_name, codigo)
    except ErrorEnvioActivacion:
        logger.exception("No se pudo reenviar el código de verificación.")
        messages.error(request, "No pudimos enviar otro código. Inténtalo más tarde.")
    else:
        pendiente.codigo_hash = make_password(codigo)
        pendiente.creado = ahora
        pendiente.expira = ahora + TIEMPO_CODIGO
        pendiente.intentos = 0
        pendiente.save(update_fields=["codigo_hash", "creado", "expira", "intentos"])
        messages.success(request, "Enviamos un nuevo código. El anterior dejó de ser válido.")
    return redirect("verificar_codigo")


def activar_cuenta(request, uidb64, token):
    User = get_user_model()
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        usuario = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, UnicodeDecodeError, User.DoesNotExist):
        usuario = None

    if usuario is None or not default_token_generator.check_token(usuario, token):
        messages.error(request, "El enlace de activación no es válido o ya venció.")
        return redirect("login")
    if usuario.is_active:
        messages.info(request, "Esta cuenta ya estaba activada. Puedes iniciar sesión.")
        return redirect("login")

    usuario.is_active = True
    usuario.save(update_fields=["is_active"])
    messages.success(request, "Tu cuenta fue activada. Ya puedes iniciar sesión.")
    return redirect("login")


def iniciar_sesion(request):
    if request.user.is_authenticated:
        return redirect("inicio")
    siguiente = request.POST.get("next") or request.GET.get("next", "")
    error = None
    if request.method == "POST":
        usuario = authenticate(request, username=request.POST.get("username", "").strip(), password=request.POST.get("password", ""))
        if usuario:
            login(request, usuario)
            messages.success(request, f"Hola de nuevo, {usuario.first_name or usuario.username}.")
            seguro = url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}, require_https=request.is_secure())
            return redirect(siguiente if siguiente and seguro else "inicio")
        error = "Usuario o contraseña incorrectos."
    return render(request, "app_usuarios/login.html", {"error": error, "siguiente": siguiente})


@require_POST
def cerrar_sesion(request):
    logout(request)
    messages.info(request, "Su sesión se cerró correctamente.")
    return redirect("inicio")


@login_required
def perfil(request):
    perfil_cliente, _ = Perfil.objects.get_or_create(usuario=request.user)
    errores = []
    if request.method == "POST":
        datos = {
            "first_name": request.POST.get("first_name", "").strip(),
            "last_name": request.POST.get("last_name", "").strip(),
            "telefono": request.POST.get("telefono", "").strip(),
            "direccion": request.POST.get("direccion", "").strip(),
            "barrio": request.POST.get("barrio", "").strip(),
        }
        if not datos["first_name"] or len(datos["first_name"]) > 150:
            errores.append("Ingrese un nombre de hasta 150 caracteres.")
        if not datos["last_name"] or len(datos["last_name"]) > 150:
            errores.append("Ingrese un apellido de hasta 150 caracteres.")
        if not datos["telefono"].isascii() or not datos["telefono"].isdigit() or not 7 <= len(datos["telefono"]) <= 15:
            errores.append("El teléfono debe contener entre 7 y 15 números.")
        if not datos["direccion"] or len(datos["direccion"]) > 200:
            errores.append("Ingrese una dirección de hasta 200 caracteres.")
        if not datos["barrio"] or len(datos["barrio"]) > 80:
            errores.append("Ingrese un barrio de hasta 80 caracteres.")
        if not errores:
            with transaction.atomic():
                request.user.first_name = datos["first_name"]
                request.user.last_name = datos["last_name"]
                request.user.save(update_fields=["first_name", "last_name"])
                perfil_cliente.telefono = datos["telefono"]
                perfil_cliente.direccion = datos["direccion"]
                perfil_cliente.barrio = datos["barrio"]
                perfil_cliente.save(update_fields=["telefono", "direccion", "barrio"])
            messages.success(request, "Sus datos se actualizaron correctamente.")
            return redirect("perfil")
        request.user.first_name = datos["first_name"]
        request.user.last_name = datos["last_name"]
        perfil_cliente.telefono = datos["telefono"]
        perfil_cliente.direccion = datos["direccion"]
        perfil_cliente.barrio = datos["barrio"]
    mascotas = Mascota.objects.filter(propietario=request.user)
    return render(request, "app_usuarios/perfil.html", {"perfil": perfil_cliente, "mascotas": mascotas, "errores": errores})


@login_required
def nueva_mascota(request):
    errores, datos = [], {}
    if request.method == "POST":
        datos = {campo: request.POST.get(campo, "").strip() for campo in ("nombre", "especie", "raza", "edad_anios")}
        if not datos["nombre"]:
            errores.append("El nombre de la mascota es obligatorio.")
        elif len(datos["nombre"]) > 60:
            errores.append("El nombre de la mascota no puede superar 60 caracteres.")
        if datos["especie"] not in {codigo for codigo, _ in Mascota.ESPECIES}:
            errores.append("Seleccione una especie válida.")
        if not (datos["edad_anios"].isascii() and datos["edad_anios"].isdigit() and len(datos["edad_anios"]) <= 2 and int(datos["edad_anios"]) <= 40):
            errores.append("La edad debe ser un número entero entre 0 y 40.")
        if len(datos["raza"]) > 60:
            errores.append("La raza no puede superar 60 caracteres.")
        if not errores:
            Mascota.objects.create(propietario=request.user, nombre=datos["nombre"], especie=datos["especie"], raza=datos["raza"], edad_anios=int(datos["edad_anios"]))
            messages.success(request, f"Registramos a {datos['nombre']}.")
            return redirect("perfil")
    return render(request, "app_usuarios/mascota_form.html", {
        "errores": errores,
        "datos": datos,
        "especies": Mascota.ESPECIES,
    })
