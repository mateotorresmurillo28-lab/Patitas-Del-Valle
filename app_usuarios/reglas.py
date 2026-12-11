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
    try:
        cantidad = int(valor)
    except (TypeError, ValueError):
        return False
    return cantidad > 0 and (maximo is None or cantidad <= maximo)


def validar_direccion(texto):
    return 5 <= len((texto or "").strip()) <= 200


def precio_valido(valor):
    try:
        return Decimal(str(valor)) > 0
    except (InvalidOperation, TypeError, ValueError):
        return False


def minutos_de_slot_validos(minuto):
    return minuto in (0, 30)


def calcular_total(precio, cantidad):
    return Decimal(str(precio)) * int(cantidad)
