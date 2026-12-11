import re

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import Mascota, Perfil
from .permisos import crear_roles

CAMPOS_REGISTRO = ("username", "first_name", "last_name", "email", "telefono", "direccion", "barrio")


def validar_registro(datos, password, password2):
    errores = []
    username = datos.get("username", "").strip()
    nombre = datos.get("first_name", "").strip()
    correo = datos.get("email", "").strip()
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
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", correo):
        errores.append("El correo electrónico no es válido.")
    elif User.objects.filter(email__iexact=correo).exists():
        errores.append("Ya existe una cuenta con ese correo electrónico.")
    if telefono and not telefono.isdigit():
        errores.append("El teléfono debe contener solo números.")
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
    errores, datos = [], {}
    if request.method == "POST":
        datos = {campo: request.POST.get(campo, "").strip() for campo in CAMPOS_REGISTRO}
        password = request.POST.get("password", "")
        errores = validar_registro(datos, password, request.POST.get("password2", ""))
        if not errores:
            User = get_user_model()
            usuario = User.objects.create_user(
                username=datos["username"], email=datos["email"], password=password,
                first_name=datos["first_name"], last_name=datos["last_name"],
            )
            Perfil.objects.create(usuario=usuario, telefono=datos["telefono"], direccion=datos["direccion"], barrio=datos["barrio"])
            cliente, _ = crear_roles()
            usuario.groups.add(cliente)
            login(request, usuario)
            messages.success(request, f"¡Bienvenido(a), {usuario.first_name}! Su cuenta fue creada correctamente.")
            return redirect("inicio")
    return render(request, "app_usuarios/registro.html", {"errores": errores, "datos": datos})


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
    mascotas = Mascota.objects.filter(propietario=request.user)
    return render(request, "app_usuarios/perfil.html", {"perfil": perfil_cliente, "mascotas": mascotas})


@login_required
def nueva_mascota(request):
    errores, datos = [], {}
    if request.method == "POST":
        datos = {campo: request.POST.get(campo, "").strip() for campo in ("nombre", "especie", "raza", "edad_anios")}
        if not datos["nombre"]:
            errores.append("El nombre de la mascota es obligatorio.")
        if datos["especie"] not in {codigo for codigo, _ in Mascota.ESPECIES}:
            errores.append("Seleccione una especie válida.")
        if not datos["edad_anios"].isdigit() or int(datos["edad_anios"] or 0) > 40:
            errores.append("La edad debe ser un número entero entre 0 y 40.")
        if not errores:
            Mascota.objects.create(propietario=request.user, nombre=datos["nombre"], especie=datos["especie"], raza=datos["raza"], edad_anios=int(datos["edad_anios"]))
            messages.success(request, f"Registramos a {datos['nombre']}.")
            return redirect("perfil")
    return render(request, "app_usuarios/mascota_form.html", {
        "errores": errores,
        "datos": datos,
        "especies": Mascota.ESPECIES,
    })
