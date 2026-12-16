#!/usr/bin/env python3
"""
Transforma los archivos Excel legados de Contabilidad ('Cost Center Structure' y 'Cuenta_Chan')
al formato estandarizado de POST /v1/cargas (ESTRUCTURA, CUENTAS y MAPEO).

Uso:
  python3 infra/scripts/preparar_migracion_excel.py \
      --estructura data/Cost_Center_Structure.xlsx \
      --cuentas data/Cuenta_Chan.xlsx \
      --vigente-desde 2026-01-01 \
      --salida data/migracion_lista
"""
import argparse
import re
from pathlib import Path
from openpyxl import Workbook, load_workbook


def limpiar_texto(val) -> str:
    if val is None:
        return ""
    return re.sub(r"\s+", " ", str(val).strip())


def normalizar_arcs(val) -> str:
    digitos = re.sub(r"\D", "", str(val or ""))
    return digitos.zfill(6) if digitos else ""


def normalizar_cuenta(val) -> str:
    digitos = re.sub(r"\D", "", str(val or ""))
    return digitos.zfill(8) if digitos else ""


def normalizar_compania(val) -> str:
    digitos = re.sub(r"\D", "", str(val or ""))
    return digitos.zfill(3) if digitos else "041"


def normalizar_canal(val) -> str:
    digitos = re.sub(r"\D", "", str(val or ""))
    return digitos.zfill(3) if digitos else ""


def indice_columnas(encabezados_raw) -> dict[str, int]:
    mapa = {}
    for idx, h in enumerate(encabezados_raw):
        if h is not None:
            clave = limpiar_texto(h).lower()
            mapa[clave] = idx
    return mapa


def buscar_col(mapa: dict[str, int], candidatos: list[str]) -> int | None:
    for c in candidatos:
        for k, idx in mapa.items():
            if c in k:
                return idx
    return None


def transformar_estructura(ruta_in: Path, ruta_out: Path, vigente_desde: str) -> tuple[int, list[str]]:
    wb_in = load_workbook(ruta_in, read_only=True, data_only=True)
    ws_in = wb_in.active
    filas = ws_in.iter_rows(values_only=True)
    headers = indice_columnas(next(filas))

    idx_nombre = buscar_col(headers, ["nombre", "center name", "centro", "descripcion"])
    idx_arcs = buscar_col(headers, ["arcs", "cost center", "cc"])
    idx_s21 = buscar_col(headers, ["s21", "sistema 21", "depto"])
    idx_edm = buscar_col(headers, ["edm"])
    idx_grupo = buscar_col(headers, ["grupo", "group", "division"])
    idx_canal = buscar_col(headers, ["canal", "channel"])
    idx_libro = buscar_col(headers, ["libro", "ledger"])
    idx_comp = buscar_col(headers, ["compania", "compañia", "company"])
    idx_prod = buscar_col(headers, ["producto", "gl", "product"])
    idx_proy = buscar_col(headers, ["proyecto", "project"])

    wb_out = Workbook()
    ws_out = wb_out.active
    ws_out.title = "ESTRUCTURA"
    ws_out.append([
        "vigente_desde", "nombre", "arcs", "s21", "edm",
        "grupo", "canal", "libro", "compania", "producto_omision", "proyecto_omision",
    ])

    arcs_vistos: set[str] = set()
    advertencias: list[str] = []
    total = 0

    for num_fila, row in enumerate(filas, start=2):
        if not row or all(v is None or str(v).strip() == "" for v in row):
            continue

        arcs = normalizar_arcs(row[idx_arcs]) if idx_arcs is not None else ""
        nombre = limpiar_texto(row[idx_nombre]) if idx_nombre is not None else ""
        if not arcs and not nombre:
            continue

        if arcs in arcs_vistos:
            advertencias.append(f"[ESTRUCTURA fila {num_fila}] ARCS duplicado en archivo: {arcs}")
            continue
        if arcs:
            arcs_vistos.add(arcs)

        s21 = limpiar_texto(row[idx_s21]).upper() if idx_s21 is not None else ""
        edm = limpiar_texto(row[idx_edm]) if idx_edm is not None else ""
        grupo = limpiar_texto(row[idx_grupo]).upper() if idx_grupo is not None else ""
        canal = normalizar_canal(row[idx_canal]) if idx_canal is not None else ""
        libro = (limpiar_texto(row[idx_libro]).upper() if idx_libro is not None else "") or "ACU"
        compania = normalizar_compania(row[idx_comp]) if idx_comp is not None else "041"
        prod = (limpiar_texto(row[idx_prod]).upper() if idx_prod is not None else "") or None
        proy = (limpiar_texto(row[idx_proy]) if idx_proy is not None else "") or "000-0000-000"

        ws_out.append([
            vigente_desde, nombre, arcs, s21 or None, edm or None,
            grupo, canal, libro, compania, prod, proy,
        ])
        total += 1

    wb_in.close()
    wb_out.save(ruta_out)
    return total, advertencias


def transformar_cuentas(ruta_in: Path, ruta_out: Path, vigente_desde: str) -> tuple[int, list[str]]:
    wb_in = load_workbook(ruta_in, read_only=True, data_only=True)
    ws_in = wb_in.active
    filas = ws_in.iter_rows(values_only=True)
    headers = indice_columnas(next(filas))

    idx_sis = buscar_col(headers, ["sistema", "system", "origen"])
    idx_conc = buscar_col(headers, ["concepto", "concept", "gasto", "rubro"])
    idx_cta = buscar_col(headers, ["cuenta", "account", "natural"])
    idx_nom = buscar_col(headers, ["nombre", "descripcion", "description"])

    wb_out = Workbook()
    ws_out = wb_out.active
    ws_out.title = "CUENTAS"
    ws_out.append(["vigente_desde", "sistema", "concepto", "cuenta", "nombre_cuenta"])

    llaves_vistas: set[tuple[str, str]] = set()
    advertencias: list[str] = []
    total = 0

    for num_fila, row in enumerate(filas, start=2):
        if not row or all(v is None or str(v).strip() == "" for v in row):
            continue

        sistema = (limpiar_texto(row[idx_sis]).upper() if idx_sis is not None else "") or "BT"
        concepto_raw = limpiar_texto(row[idx_conc]).upper() if idx_conc is not None else ""
        concepto = re.sub(r"[^A-Z0-9_]+", "_", concepto_raw).strip("_")
        cuenta = normalizar_cuenta(row[idx_cta]) if idx_cta is not None else ""
        nombre_cta = limpiar_texto(row[idx_nom]) if idx_nom is not None else cuenta

        if not concepto and not cuenta:
            continue

        if (sistema, concepto) in llaves_vistas:
            advertencias.append(f"[CUENTAS fila {num_fila}] Concepto duplicado: {sistema}/{concepto}")
            continue
        llaves_vistas.add((sistema, concepto))

        ws_out.append([vigente_desde, sistema, concepto, cuenta, nombre_cta or cuenta])
        total += 1

    wb_in.close()
    wb_out.save(ruta_out)
    return total, advertencias


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepara Excel de migración para Maestros Contables.")
    parser.add_argument("--estructura", type=Path, help="Ruta a Cost Center Structure.xlsx")
    parser.add_argument("--cuentas", type=Path, help="Ruta a Cuenta_Chan.xlsx")
    parser.add_argument("--vigente-desde", default="2026-01-01", help="Fecha YYYY-MM-DD (default: 2026-01-01)")
    parser.add_argument("--salida", type=Path, default=Path("data/migracion_lista"), help="Carpeta de salida")
    args = parser.parse_args()

    args.salida.mkdir(parents=True, exist_ok=True)

    if args.estructura:
        out_est = args.salida / "01_carga_estructura.xlsx"
        n, adv = transformar_estructura(args.estructura, out_est, args.vigente_desde)
        print(f"Generado {out_est}: {n} centros listos.")
        for a in adv:
            print("  AVISO:", a)

    if args.cuentas:
        out_cta = args.salida / "02_carga_cuentas.xlsx"
        n, adv = transformar_cuentas(args.cuentas, out_cta, args.vigente_desde)
        print(f"Generado {out_cta}: {n} reglas de cuenta listas.")
        for a in adv:
            print("  AVISO:", a)


if __name__ == "__main__":
    main()
