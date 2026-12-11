"""Convierte el reporte JUnit XML de pytest en una tabla CSV legible."""
import csv
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def convertir(entrada="resultados.xml", salida="informe_pruebas.csv"):
    ruta_xml = Path(entrada)
    if not ruta_xml.exists():
        raise FileNotFoundError(f"No existe {ruta_xml}. Ejecuta pytest con --junitxml={ruta_xml} primero.")

    raiz = ET.parse(ruta_xml).getroot()
    casos = raiz.findall(".//testcase")
    with Path(salida).open("w", newline="", encoding="utf-8-sig") as archivo:
        escritor = csv.writer(archivo, delimiter=";")
        escritor.writerow(["Archivo", "Prueba", "Resultado", "Duración (s)", "Detalle"])
        for caso in casos:
            fallo = caso.find("failure")
            error = caso.find("error")
            omitida = caso.find("skipped")
            nodo = next((elemento for elemento in (fallo, error, omitida) if elemento is not None), None)
            resultado = "FALLÓ" if fallo is not None else "ERROR" if error is not None else "OMITIDA" if omitida is not None else "PASÓ"
            detalle = " ".join((nodo.get("message", "") + " " + (nodo.text or "")).split()) if nodo is not None else ""
            escritor.writerow([caso.get("classname", ""), caso.get("name", ""), resultado, caso.get("time", "0"), detalle])

    totales = raiz if raiz.tag in {"testsuite", "testsuites"} else None
    pruebas = len(casos)
    fallidas = sum(c.find("failure") is not None or c.find("error") is not None for c in casos)
    omitidas = sum(c.find("skipped") is not None for c in casos)
    print(f"Informe creado: {salida}")
    print(f"Pruebas: {pruebas} | Aprobadas: {pruebas - fallidas - omitidas} | Fallidas: {fallidas} | Omitidas: {omitidas}")
    return totales


if __name__ == "__main__":
    try:
        convertir(*(sys.argv[1:3]))
    except (OSError, ET.ParseError) as exc:
        print(f"Error al generar el informe: {exc}", file=sys.stderr)
        raise SystemExit(1)
