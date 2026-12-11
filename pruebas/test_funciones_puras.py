import pytest

from app_usuarios.reglas import (
    calcular_total, correo_valido, minutos_de_slot_validos, nombre_valido,
    normalizar_nombre, precio_valido, validar_cantidad, validar_direccion,
)


@pytest.mark.parametrize("entrada,esperado", [("  Ana   María ", "Ana María"), ("Rocky", "Rocky"), ("", "")], ids=["espacios", "normal", "vacio"])
def test_normalizar_nombre(entrada, esperado):
    assert normalizar_nombre(entrada) == esperado


@pytest.mark.parametrize("correo,esperado", [("ana@correo.example", True), ("sin-arroba", False), ("a@b", False)], ids=["valido", "sin-arroba", "sin-dominio"])
def test_correo_valido(correo, esperado):
    assert correo_valido(correo) is esperado


def test_nombre_valido():
    assert nombre_valido("Ana")
    assert not nombre_valido("A")


@pytest.mark.parametrize("cantidad,maximo,esperado", [(1, 5, True), (5, 5, True), (6, 5, False), (0, 5, False), ("abc", 5, False)], ids=["minimo", "limite-stock", "supera-stock", "cero", "texto"])
def test_validar_cantidad(cantidad, maximo, esperado):
    assert validar_cantidad(cantidad, maximo) is esperado


def test_validar_direccion():
    assert validar_direccion("Calle ficticia 123")
    assert not validar_direccion("  ")


def test_precio_valido():
    assert precio_valido("12500.50")
    assert not precio_valido("-1")
    assert not precio_valido("abc")


@pytest.mark.parametrize("minuto,esperado", [(0, True), (30, True), (15, False), (60, False)])
def test_minutos_de_slot_validos(minuto, esperado):
    assert minutos_de_slot_validos(minuto) is esperado


def test_calcular_total():
    assert calcular_total("12500", 2) == 25000
