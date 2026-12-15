"""Helpers for the session cart. Session keys are strings for JSON storage."""
from decimal import Decimal
from uuid import uuid4

from app_catalogo.models import Producto, Servicio
from app_usuarios.models import Mascota

CLAVE_SESION = "carrito"
CLAVE_SERVICIOS_SESION = "carrito_servicios"


def leer(request):
    bruto = request.session.get(CLAVE_SESION, {})
    if not isinstance(bruto, dict):
        return {}
    limpio = {}
    for clave, valor in bruto.items():
        if not isinstance(clave, (int, str)) or isinstance(clave, bool):
            continue
        if isinstance(clave, str) and (not clave.isascii() or not clave.isdecimal()):
            continue
        if isinstance(valor, bool) or not isinstance(valor, (int, str)):
            continue
        if isinstance(valor, str) and (not valor.isascii() or not valor.isdecimal()):
            continue
        try:
            producto_id = int(clave)
            cantidad = int(valor)
        except (TypeError, ValueError, OverflowError):
            continue
        if producto_id > 0 and cantidad > 0:
            limpio[str(producto_id)] = cantidad
    return limpio


def guardar(request, carrito):
    request.session[CLAVE_SESION] = carrito
    request.session.modified = True


def leer_servicios(request):
    """Lee y limpia las citas de servicio guardadas en la sesión."""
    bruto = request.session.get(CLAVE_SERVICIOS_SESION, [])
    if not isinstance(bruto, list):
        return []
    limpios = []
    for linea in bruto:
        if not isinstance(linea, dict):
            continue
        clave = linea.get("clave")
        servicio_id = linea.get("servicio_id")
        mascota_id = linea.get("mascota_id")
        fecha_hora = linea.get("fecha_hora")
        observaciones = linea.get("observaciones", "")
        if not isinstance(clave, str) or len(clave) > 40:
            continue
        if not all(isinstance(valor, (int, str)) and str(valor).isascii() and str(valor).isdecimal()
                   for valor in (servicio_id, mascota_id)):
            continue
        if not isinstance(fecha_hora, str) or len(fecha_hora) != 16:
            continue
        if not isinstance(observaciones, str):
            continue
        limpios.append({
            "clave": clave,
            "servicio_id": int(servicio_id),
            "mascota_id": int(mascota_id),
            "fecha_hora": fecha_hora,
            "observaciones": observaciones[:200],
        })
    return limpios


def agregar_servicio(request, servicio, mascota, fecha_hora, observaciones=""):
    """Guarda el servicio solicitado con la mascota y hora elegidas."""
    lineas = leer_servicios(request)
    clave = str(uuid4())
    lineas.append({
        "clave": clave,
        "servicio_id": servicio.pk,
        "mascota_id": mascota.pk,
        "fecha_hora": fecha_hora.strftime("%Y-%m-%dT%H:%M"),
        "observaciones": observaciones[:200],
    })
    request.session[CLAVE_SERVICIOS_SESION] = lineas
    request.session.modified = True
    return clave


def quitar_servicio(request, clave):
    """Elimina de la bolsa una cita de servicio seleccionada."""
    request.session[CLAVE_SERVICIOS_SESION] = [
        linea for linea in leer_servicios(request) if linea["clave"] != clave
    ]
    request.session.modified = True


def cantidad_de(request, producto_id):
    return leer(request).get(str(producto_id), 0)


def agregar(request, producto_id, cantidad=1):
    if not validar_cantidad(cantidad):
        return False
    carrito = leer(request).copy()
    clave = str(producto_id)
    carrito[clave] = carrito.get(clave, 0) + cantidad
    guardar(request, carrito)
    return True


def fijar(request, producto_id, cantidad):
    if isinstance(cantidad, bool) or not isinstance(cantidad, int) or cantidad < 0:
        return False
    carrito = leer(request).copy()
    clave = str(producto_id)
    if cantidad <= 0:
        carrito.pop(clave, None)
    else:
        carrito[clave] = cantidad
    guardar(request, carrito)
    return True


def quitar(request, producto_id):
    fijar(request, producto_id, 0)


def vaciar(request):
    guardar(request, {})
    request.session[CLAVE_SERVICIOS_SESION] = []
    request.session.modified = True


def cantidad_total(request):
    return sum(leer(request).values()) + len(leer_servicios(request))


def detallar(request):
    carrito = leer(request)
    ids = []
    for clave in carrito:
        try:
            ids.append(int(clave))
        except (TypeError, ValueError):
            continue
    productos = Producto.objects.filter(id__in=ids)
    items, total = [], Decimal("0")
    for producto in productos:
        cantidad = carrito.get(str(producto.id), 0)
        subtotal = producto.precio * cantidad
        items.append({
            "tipo": "producto", "producto": producto, "servicio": None,
            "nombre": producto.nombre, "clave": str(producto.pk),
            "cantidad": cantidad, "subtotal": subtotal,
        })
        total += subtotal
    servicios_sesion = leer_servicios(request)
    servicio_ids = {linea["servicio_id"] for linea in servicios_sesion}
    mascota_ids = {linea["mascota_id"] for linea in servicios_sesion}
    servicios = {obj.pk: obj for obj in Servicio.objects.filter(pk__in=servicio_ids)}
    mascotas = {
        obj.pk: obj for obj in Mascota.objects.filter(
            pk__in=mascota_ids, propietario=request.user
        )
    } if getattr(request, "user", None) and request.user.is_authenticated else {}
    for linea in servicios_sesion:
        servicio = servicios.get(linea["servicio_id"])
        mascota = mascotas.get(linea["mascota_id"])
        if servicio is None or mascota is None:
            continue
        items.append({
            "tipo": "servicio", "producto": None, "servicio": servicio,
            "nombre": servicio.nombre, "clave": linea["clave"], "cantidad": 1,
            "mascota": mascota, "fecha": linea["fecha_hora"][:10],
            "hora": linea["fecha_hora"][11:], "cita_datos": linea,
            "subtotal": servicio.precio,
        })
        total += servicio.precio
    return items, total


def entero(valor, defecto=1):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return defecto


def validar_cantidad(valor):
    return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0
