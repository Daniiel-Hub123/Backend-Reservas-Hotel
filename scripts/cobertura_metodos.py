"""Calcula la cobertura de métodos de `app/` a partir del JSON generado por Coverage.py.

Uso:
    python -m coverage run -m unittest discover -s tests -v
    python -m coverage json -o coverage.json
    python scripts/cobertura_metodos.py --json coverage.json --minimo 60
"""
from __future__ import annotations

import argparse
import ast
import json
import pathlib
import sys
from collections import defaultdict


def extraer_metodos(archivo: pathlib.Path) -> list[dict[str, object]]:
    """Devuelve las funciones y métodos con cuerpo ejecutable de un archivo Python."""
    fuente = archivo.read_text(encoding="utf-8")
    arbol = ast.parse(fuente, filename=str(archivo))
    resultados: list[dict[str, object]] = []

    def visitar(nodo: ast.AST, prefijo: str = "") -> None:
        for hijo in ast.iter_child_nodes(nodo):
            if isinstance(hijo, ast.ClassDef):
                visitar(hijo, f"{prefijo}{hijo.name}.")
            elif isinstance(hijo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                nombre = f"{prefijo}{hijo.name}"
                # Excluir la primera sentencia si es un docstring literal.
                cuerpo = list(hijo.body)
                if (
                    cuerpo
                    and isinstance(cuerpo[0], ast.Expr)
                    and isinstance(cuerpo[0].value, ast.Constant)
                    and isinstance(cuerpo[0].value.value, str)
                ):
                    cuerpo = cuerpo[1:]
                inicio = cuerpo[0].lineno if cuerpo else hijo.lineno
                fin = getattr(hijo, "end_lineno", inicio) or inicio
                resultados.append({
                    "nombre": nombre,
                    "inicio": inicio,
                    "fin": fin,
                    "linea_def": hijo.lineno,
                })
                # Visitar funciones anidadas si existieran (p. ej. manejadores/closures).
                visitar(hijo, f"{nombre}.")

    visitar(arbol)
    return resultados


def normalizar_ruta(ruta: str) -> str:
    return ruta.replace("\\", "/")


def analizar_cobertura_metodos(ruta_json: pathlib.Path, raiz: pathlib.Path) -> dict[str, object]:
    datos = json.loads(ruta_json.read_text(encoding="utf-8"))
    archivos_cov = {normalizar_ruta(k): v for k, v in datos.get("files", {}).items()}

    por_modulo: dict[str, dict[str, int]] = defaultdict(lambda: {"cubiertos": 0, "total": 0})
    por_capa: dict[str, dict[str, int]] = defaultdict(lambda: {"cubiertos": 0, "total": 0})
    detalle_metodos: list[dict[str, object]] = []

    carpeta_app = raiz / "app"
    for archivo in sorted(carpeta_app.rglob("*.py")):
        if archivo.name == "__init__.py":
            continue
        rel = normalizar_ruta(str(archivo.relative_to(raiz)))
        info_cov = archivos_cov.get(rel, {})
        ejecutadas = set(info_cov.get("executed_lines", []))
        faltantes = set(info_cov.get("missing_lines", []))

        partes = rel.split("/")
        modulo = partes[1] if len(partes) > 2 else "nucleo"
        capa = archivo.stem if len(partes) > 2 else archivo.stem

        for metodo in extraer_metodos(archivo):
            rango = set(range(int(metodo["inicio"]), int(metodo["fin"]) + 1))
            lineas_ejecutadas = sorted(rango & ejecutadas)
            lineas_faltantes = sorted(rango & faltantes)
            cubierto = bool(lineas_ejecutadas)

            por_modulo[modulo]["total"] += 1
            por_capa[capa]["total"] += 1
            if cubierto:
                por_modulo[modulo]["cubiertos"] += 1
                por_capa[capa]["cubiertos"] += 1

            detalle_metodos.append({
                "archivo": rel,
                "modulo": modulo,
                "capa": capa,
                "metodo": metodo["nombre"],
                "cubierto": cubierto,
                "lineas_ejecutadas": len(lineas_ejecutadas),
                "lineas_faltantes": len(lineas_faltantes),
            })

    total = len(detalle_metodos)
    cubiertos = sum(1 for m in detalle_metodos if m["cubierto"])
    porcentaje = round((cubiertos / total * 100), 2) if total else 0.0

    return {
        "totales": {
            "metodos_cubiertos": cubiertos,
            "metodos_totales": total,
            "porcentaje_metodos": porcentaje,
            "sentencias_porcentaje": round(datos.get("totals", {}).get("percent_covered", 0.0), 2),
            "sentencias_cubiertas": datos.get("totals", {}).get("covered_lines", 0),
            "sentencias_totales": datos.get("totals", {}).get("num_statements", 0),
            "ramas_cubiertas": datos.get("totals", {}).get("covered_branches", 0),
            "ramas_totales": datos.get("totals", {}).get("num_branches", 0),
        },
        "por_modulo": dict(por_modulo),
        "por_capa": dict(por_capa),
        "metodos": detalle_metodos,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verifica la cobertura de métodos desde coverage.json.")
    parser.add_argument("--json", dest="ruta_json", default="coverage.json", help="Ruta al archivo coverage.json.")
    parser.add_argument("--minimo", type=float, default=60.0, help="Porcentaje mínimo requerido de métodos.")
    parser.add_argument("--salida-json", dest="salida_json", default=None, help="Archivo opcional para guardar el resumen.")
    args = parser.parse_args()

    raiz = pathlib.Path(__file__).resolve().parent.parent
    ruta_json = (raiz / args.ruta_json) if not pathlib.Path(args.ruta_json).is_absolute() else pathlib.Path(args.ruta_json)
    resumen = analizar_cobertura_metodos(ruta_json, raiz)
    totales = resumen["totales"]

    print("=== REPORTE DE COBERTURA POR MÓDULO (MÉTODOS) ===")
    print(f"{'Módulo':<18} {'Cubiertos':>10} {'Totales':>10} {'Cobertura':>11}")
    print("-" * 52)
    for mod, datos in sorted(resumen["por_modulo"].items()):
        pct = (datos["cubiertos"] / datos["total"] * 100) if datos["total"] else 0.0
        print(f"{mod:<18} {datos['cubiertos']:>10} {datos['total']:>10} {pct:>10.2f}%")

    print("\n=== REPORTE DE COBERTURA POR CAPA (MÉTODOS) ===")
    print(f"{'Capa':<18} {'Cubiertos':>10} {'Totales':>10} {'Cobertura':>11}")
    print("-" * 52)
    for capa, datos in sorted(resumen["por_capa"].items()):
        pct = (datos["cubiertos"] / datos["total"] * 100) if datos["total"] else 0.0
        print(f"{capa:<18} {datos['cubiertos']:>10} {datos['total']:>10} {pct:>10.2f}%")

    print("\n=== RESUMEN GLOBAL ===")
    print(
        f"Métodos cubiertos: {totales['metodos_cubiertos']}/{totales['metodos_totales']} "
        f"({totales['porcentaje_metodos']:.2f}%) | Mínimo requerido: {args.minimo:.2f}%"
    )
    print(
        f"Sentencias (Coverage.py): {totales['sentencias_cubiertas']}/{totales['sentencias_totales']} | "
        f"Ramas: {totales['ramas_cubiertas']}/{totales['ramas_totales']} | "
        f"Total Coverage.py: {totales['sentencias_porcentaje']:.2f}%"
    )

    if args.salida_json:
        destino = pathlib.Path(args.salida_json)
        destino.write_text(json.dumps(resumen, indent=2, ensure_ascii=False), encoding="utf-8")

    return 0 if totales["porcentaje_metodos"] >= args.minimo else 1


if __name__ == "__main__":
    raise SystemExit(main())
