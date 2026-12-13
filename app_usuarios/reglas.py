"""Validaciones pequeñas y sin acceso a base de datos."""
from decimal import Decimal, InvalidOperation
import re


def normalizar_nombre(texto):
    return " ".join((texto or "").split())


def nombre_valido(texto):
    return len(normalizar_nombre(texto)) >= 2


def correo_valido(texto):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", (texto or "").strip()))


def validar_cantidad(valor, maximo=None):
    if isinstance(valor, bool):
        return False
    if isinstance(valor, int):
        cantidad = valor
    elif isinstance(valor, str) and valor.isascii() and valor.isdigit():
        cantidad = int(valor)
    else:
        return False
    if maximo is not None and (isinstance(maximo, bool) or not isinstance(maximo, int)):
        return False
    return cantidad > 0 and (maximo is None or cantidad <= maximo)


def validar_direccion(texto):
    return 5 <= len((texto or "").strip()) <= 200


def precio_valido(valor):
    try:
        precio = Decimal(str(valor))
        return precio.is_finite() and precio > 0
    except (InvalidOperation, TypeError, ValueError):
        return False


def minutos_de_slot_validos(minuto):
    return minuto in (0, 30)


def calcular_total(precio, cantidad):
    if not precio_valido(precio) or not validar_cantidad(cantidad):
        raise ValueError("El precio debe ser positivo y la cantidad un entero mayor que cero.")
    return Decimal(str(precio)) * cantidad
