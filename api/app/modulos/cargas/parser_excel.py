from datetime import date, datetime
import io
import re
from typing import Any
from openpyxl import load_workbook
from sqlalchemy import text
from sqlalchemy.orm import Session

RE_ARCS = re.compile(r"^[0-9]{6}$")
RE_CUENTA = re.compile(r"^[0-9]{8}$")
RE_S21 = re.compile(r"^[A-Za-z0-9]{5}$")


def _parsear_fecha(valor: Any) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str) and valor.strip():
        try:
            return date.fromisoformat(valor.strip()[:10])
        except ValueError:
            return None
    return None


def _limpiar_str(valor: Any) -> str | None:
    if valor is None:
        return None
    s = str(valor).strip()
    return s if s else None


def _cargar_catalogos_validacion(db: Session) -> dict[str, set]:
    meses_cerrados = {
        (int(r.anio), int(r.mes))
        for r in db.execute(text("SELECT anio, mes FROM mc.meses_cerrados")).all()
    }
    grupos = {r.grupo for r in db.execute(text("SELECT grupo FROM mc.grupos WHERE activo = 1")).all()}
    canales = {r.canal for r in db.execute(text("SELECT canal FROM mc.canales WHERE activo = 1")).all()}
    productos = {
        r.producto for r in db.execute(text("SELECT producto FROM mc.productos WHERE activo = 1")).all()
    }
    proyectos = {
        r.proyecto for r in db.execute(text("SELECT proyecto FROM mc.proyectos WHERE activo = 1")).all()
    }
    companias = {
        (r.libro, r.codigo)
        for r in db.execute(text("SELECT libro, codigo FROM mc.companias WHERE activa = 1")).all()
    }
    arcs_vigentes = {
        r.codigo: int(r.centro_id)
        for r in db.execute(
            text(
                "SELECT codigo, centro_id FROM mc.centro_codigos "
                "WHERE sistema = N'ARCS' AND vigente_hasta IS NULL"
            )
        ).all()
    }
    reglas_vigentes = {
        (r.sistema, r.concepto)
        for r in db.execute(
            text("SELECT sistema, concepto FROM mc.reglas_imputacion WHERE vigente_hasta IS NULL")
        ).all()
    }
    mapeos_vigentes = {
        int(r.departamento_id)
        for r in db.execute(
            text("SELECT departamento_id FROM mc.departamento_centro WHERE vigente_hasta IS NULL")
        ).all()
    }

    return {
        "meses_cerrados": meses_cerrados,
        "grupos": grupos,
        "canales": canales,
        "productos": productos,
        "proyectos": proyectos,
        "companias": companias,
        "arcs_vigentes": arcs_vigentes,
        "reglas_vigentes": reglas_vigentes,
        "mapeos_vigentes": mapeos_vigentes,
    }


def _leer_filas_hoja(contenido_bytes: bytes) -> list[tuple[int, dict[str, Any]]]:
    wb = load_workbook(filename=io.BytesIO(contenido_bytes), read_only=True, data_only=True)
    ws = wb.active
    filas_iter = ws.iter_rows(values_only=True)
    try:
        encabezados_raw = next(filas_iter)
    except StopIteration:
        return []

    encabezados = [
        str(h).strip().lower() if h is not None else f"col_{idx}"
        for idx, h in enumerate(encabezados_raw)
    ]

    resultado: list[tuple[int, dict[str, Any]]] = []
    for num_fila, valores in enumerate(filas_iter, start=2):
        if all(v is None or str(v).strip() == "" for v in valores):
            continue
        fila_dict = {
            encabezados[i]: valores[i] if i < len(valores) else None
            for i in range(len(encabezados))
        }
        resultado.append((num_fila, fila_dict))
    wb.close()
    return resultado


def procesar_excel_a_staging(
    db: Session,
    carga_id: int,
    tipo: str,
    contenido_bytes: bytes,
) -> tuple[int, int, int, int]:
    ref = _cargar_catalogos_validacion(db)
    filas = _leer_filas_hoja(contenido_bytes)

    leidas = len(filas)
    agrega = 0
    cambia = 0
    rechazadas = 0

    for num_fila, f in filas:
        v_desde = _parsear_fecha(f.get("vigente_desde"))
        motivos: list[str] = []

        if not v_desde:
            motivos.append("La columna 'vigente_desde' es obligatoria y debe tener formato YYYY-MM-DD.")
        elif (v_desde.year, v_desde.month) in ref["meses_cerrados"]:
            motivos.append(f"El periodo {v_desde.year:04d}-{v_desde.month:02d} se encuentra cerrado.")

        if tipo == "ESTRUCTURA":
            nombre = _limpiar_str(f.get("nombre") or f.get("nombre_centro"))
            arcs = _limpiar_str(f.get("arcs"))
            s21 = _limpiar_str(f.get("s21"))
            edm = _limpiar_str(f.get("edm"))
            grupo = _limpiar_str(f.get("grupo"))
            canal = _limpiar_str(f.get("canal"))
            libro = _limpiar_str(f.get("libro")) or "ACU"
            compania = _limpiar_str(f.get("compania")) or "041"
            prod_om = _limpiar_str(f.get("producto_omision"))
            proy_om = _limpiar_str(f.get("proyecto_omision")) or "000-0000-000"

            if not nombre:
                motivos.append("Falta el nombre del centro.")
            if not arcs or not RE_ARCS.match(arcs):
                motivos.append("El código ARCS debe tener exactamente 6 dígitos.")
            if s21 and not RE_S21.match(s21):
                motivos.append("El código S21 debe ser alfanumérico de 5 caracteres.")
            if not grupo or grupo.upper() not in ref["grupos"]:
                motivos.append(f"El grupo '{grupo}' no existe o está inactivo.")
            if not canal or canal not in ref["canales"]:
                motivos.append(f"El canal '{canal}' no existe o está inactivo.")
            if (libro.upper(), compania) not in ref["companias"]:
                motivos.append(f"La combinación libro/compañía '{libro}/{compania}' no es válida.")
            if prod_om and prod_om.upper() not in ref["productos"]:
                motivos.append(f"El producto por omisión '{prod_om}' no existe o está inactivo.")
            if proy_om not in ref["proyectos"]:
                motivos.append(f"El proyecto por omisión '{proy_om}' no existe o está inactivo.")

            if motivos:
                accion = "RECHAZADA"
                rechazadas += 1
            elif arcs in ref["arcs_vigentes"]:
                accion = "CAMBIA"
                cambia += 1
            else:
                accion = "AGREGA"
                agrega += 1

            db.execute(
                text(
                    """
                    INSERT INTO carga.estructura_staging (
                        carga_id, fila_excel, accion, motivo_rechazo, vigente_desde,
                        nombre_centro, arcs, s21, edm, grupo, canal, libro, compania,
                        producto_omision, proyecto_omision
                    ) VALUES (
                        :carga_id, :fila, :accion, :motivo, :v_desde,
                        :nombre, :arcs, :s21, :edm, :grupo, :canal, :libro, :compania,
                        :prod_om, :proy_om
                    )
                    """
                ),
                {
                    "carga_id": carga_id,
                    "fila": num_fila,
                    "accion": accion,
                    "motivo": "; ".join(motivos) if motivos else None,
                    "v_desde": v_desde,
                    "nombre": nombre,
                    "arcs": arcs,
                    "s21": s21.upper() if s21 else None,
                    "edm": edm,
                    "grupo": grupo.upper() if grupo else None,
                    "canal": canal,
                    "libro": libro.upper(),
                    "compania": compania,
                    "prod_om": prod_om.upper() if prod_om else None,
                    "proy_om": proy_om,
                },
            )

        elif tipo == "CUENTAS":
            sistema = (_limpiar_str(f.get("sistema")) or "BT").upper()
            concepto = _limpiar_str(f.get("concepto"))
            cuenta = _limpiar_str(f.get("cuenta"))
            nombre_cuenta = _limpiar_str(f.get("nombre_cuenta"))

            if not concepto:
                motivos.append("Falta el código de concepto.")
            if not cuenta or not RE_CUENTA.match(cuenta):
                motivos.append("La cuenta contable debe tener exactamente 8 dígitos.")

            if motivos:
                accion = "RECHAZADA"
                rechazadas += 1
            elif (sistema, concepto.upper()) in ref["reglas_vigentes"]:
                accion = "CAMBIA"
                cambia += 1
            else:
                accion = "AGREGA"
                agrega += 1

            db.execute(
                text(
                    """
                    INSERT INTO carga.cuentas_staging (
                        carga_id, fila_excel, accion, motivo_rechazo, vigente_desde,
                        sistema, concepto, cuenta, nombre_cuenta
                    ) VALUES (
                        :carga_id, :fila, :accion, :motivo, :v_desde,
                        :sistema, :concepto, :cuenta, :nombre_cuenta
                    )
                    """
                ),
                {
                    "carga_id": carga_id,
                    "fila": num_fila,
                    "accion": accion,
                    "motivo": "; ".join(motivos) if motivos else None,
                    "v_desde": v_desde,
                    "sistema": sistema,
                    "concepto": concepto.upper() if concepto else None,
                    "cuenta": cuenta,
                    "nombre_cuenta": nombre_cuenta,
                },
            )

        elif tipo == "MAPEO":
            dep_raw = f.get("departamento_id")
            s21 = _limpiar_str(f.get("s21"))
            arcs = _limpiar_str(f.get("arcs"))
            centro_id: int | None = None

            try:
                dep_id = int(dep_raw) if dep_raw is not None else None
            except (ValueError, TypeError):
                dep_id = None

            if dep_id is None:
                motivos.append("El campo 'departamento_id' debe ser un entero válido.")
            if not s21 or not RE_S21.match(s21):
                motivos.append("El código S21 debe ser alfanumérico de 5 caracteres.")
            if not arcs or arcs not in ref["arcs_vigentes"]:
                motivos.append(f"El código ARCS '{arcs}' no corresponde a ningún centro vigente.")
            else:
                centro_id = ref["arcs_vigentes"][arcs]

            if motivos:
                accion = "RECHAZADA"
                rechazadas += 1
            elif dep_id in ref["mapeos_vigentes"]:
                accion = "CAMBIA"
                cambia += 1
            else:
                accion = "AGREGA"
                agrega += 1

            db.execute(
                text(
                    """
                    INSERT INTO carga.mapeo_staging (
                        carga_id, fila_excel, accion, motivo_rechazo, vigente_desde,
                        departamento_id, s21, arcs, centro_id
                    ) VALUES (
                        :carga_id, :fila, :accion, :motivo, :v_desde,
                        :dep_id, :s21, :arcs, :centro_id
                    )
                    """
                ),
                {
                    "carga_id": carga_id,
                    "fila": num_fila,
                    "accion": accion,
                    "motivo": "; ".join(motivos) if motivos else None,
                    "v_desde": v_desde,
                    "dep_id": dep_id,
                    "s21": s21.upper() if s21 else None,
                    "arcs": arcs,
                    "centro_id": centro_id,
                },
            )

    return leidas, agrega, cambia, rechazadas