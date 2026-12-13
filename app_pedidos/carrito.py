"""Helpers for the session cart. Session keys are strings for JSON storage."""
from decimal import Decimal

from app_catalogo.models import Producto

CLAVE_SESION = "carrito"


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


def cantidad_total(request):
    return sum(leer(request).values())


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
        items.append({"producto": producto, "cantidad": cantidad, "subtotal": subtotal})
        total += subtotal
    return items, total


def entero(valor, defecto=1):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return defecto


def validar_cantidad(valor):
    return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0
