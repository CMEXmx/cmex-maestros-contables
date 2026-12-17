from datetime import date
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import obtener_version_actual_bd
from app.modulos.cadenas.schemas import (
    CentroResueltoInfo,
    FaltanteItem,
    RenglonResolverInput,
    RenglonResolverOutput,
    ResolverCadenasRequest,
    ResolverCadenasResponse,
    SegmentosCadena,
)


def _resolver_renglon(
    db: Session,
    sistema: str,
    fecha_general: date,
    renglon: RenglonResolverInput,
    productos_activos: set[str],
) -> RenglonResolverOutput:
    fecha_efectiva = renglon.fecha or fecha_general
    faltantes: list[FaltanteItem] = []

    # 1. Resolver centro_id (prioridad: centro_id -> departamento_centro -> fallback s21 único)
    centro_id = renglon.centro_id
    detalle_sin_centro: str | None = None

    if centro_id is None and renglon.departamento_id is not None:
        row_dep = db.execute(
            text(
                """
                SELECT centro_id
                FROM mc.departamento_centro
                WHERE departamento_id = :dep_id
                  AND vigente_desde <= :fecha
                  AND (vigente_hasta IS NULL OR vigente_hasta >= :fecha)
                """
            ),
            {"dep_id": renglon.departamento_id, "fecha": fecha_efectiva},
        ).first()
        if row_dep:
            centro_id = row_dep.centro_id

    if centro_id is None and renglon.s21:
        s21_norm = renglon.s21.strip().upper()
        rows_s21 = db.execute(
            text(
                """
                SELECT DISTINCT cc.centro_id
                FROM mc.centro_codigos cc
                INNER JOIN mc.centros c ON c.centro_id = cc.centro_id
                WHERE cc.sistema = N'S21'
                  AND cc.codigo = :s21
                  AND cc.vigente_desde <= :fecha
                  AND (cc.vigente_hasta IS NULL OR cc.vigente_hasta >= :fecha)
                  AND c.activo = 1
                """
            ),
            {"s21": s21_norm, "fecha": fecha_efectiva},
        ).all()
        if len(rows_s21) == 1:
            centro_id = rows_s21[0].centro_id
        elif len(rows_s21) > 1:
            detalle_sin_centro = (
                f"El S21 {s21_norm} corresponde a {len(rows_s21)} centros vigentes al "
                f"{fecha_efectiva}; requiere departamento_id mapeado o centro_id"
            )
        else:
            detalle_sin_centro = (
                f"No existe centro vigente para departamento {renglon.departamento_id} "
                f"ni S21 {s21_norm} al {fecha_efectiva}"
                if renglon.departamento_id is not None
                else f"No existe centro vigente para S21 {s21_norm} al {fecha_efectiva}"
            )

    centro_row = None
    arcs_codigo: str | None = None
    s21_codigo: str | None = None
    atributos_row = None

    if centro_id is None:
        faltantes.append(
            FaltanteItem(
                codigo="SIN_CENTRO",
                detalle=detalle_sin_centro
                or f"El departamento {renglon.departamento_id} no tiene centro vigente al {fecha_efectiva}",
            )
        )
    else:
        centro_row = db.execute(
            text("SELECT centro_id, nombre, activo FROM mc.centros WHERE centro_id = :cid"),
            {"cid": centro_id},
        ).first()

        if not centro_row or not centro_row.activo:
            faltantes.append(
                FaltanteItem(
                    codigo="SIN_CENTRO",
                    detalle=f"El centro {centro_id} no existe o está inactivo al {fecha_efectiva}",
                )
            )
        else:
            # 2a. Códigos vigentes del centro (ARCS y S21)
            codigos = db.execute(
                text(
                    """
                    SELECT sistema, codigo
                    FROM mc.centro_codigos
                    WHERE centro_id = :cid
                      AND vigente_desde <= :fecha
                      AND (vigente_hasta IS NULL OR vigente_hasta >= :fecha)
                    """
                ),
                {"cid": centro_id, "fecha": fecha_efectiva},
            ).all()

            for c in codigos:
                if c.sistema == "ARCS":
                    arcs_codigo = c.codigo
                elif c.sistema == "S21":
                    s21_codigo = c.codigo

            if not arcs_codigo:
                faltantes.append(
                    FaltanteItem(
                        codigo="SIN_ARCS",
                        detalle=f"El centro {centro_id} no tiene código ARCS vigente al {fecha_efectiva}",
                    )
                )

            # 2b. Atributos vigentes del centro
            atributos_row = db.execute(
                text(
                    """
                    SELECT ca.grupo, ca.canal, ca.producto_omision, ca.proyecto_omision,
                           comp.libro, comp.codigo AS compania_codigo
                    FROM mc.centro_atributos ca
                    INNER JOIN mc.companias comp ON comp.compania_id = ca.compania_id
                    WHERE ca.centro_id = :cid
                      AND ca.vigente_desde <= :fecha
                      AND (ca.vigente_hasta IS NULL OR ca.vigente_hasta >= :fecha)
                    """
                ),
                {"cid": centro_id, "fecha": fecha_efectiva},
            ).first()

            if not atributos_row:
                faltantes.append(
                    FaltanteItem(
                        codigo="SIN_ATRIBUTOS",
                        detalle=f"El centro {centro_id} no tiene atributos vigentes al {fecha_efectiva}",
                    )
                )

    # 3. Validar GL (producto) o tomar producto_omision del centro
    gl_candidato = (renglon.producto or "").strip().upper()
    if not gl_candidato and atributos_row and atributos_row.producto_omision:
        gl_candidato = atributos_row.producto_omision.strip().upper()

    gl_valido: str | None = None
    if not gl_candidato or gl_candidato not in productos_activos:
        faltantes.append(
            FaltanteItem(
                codigo="GL_INVALIDO",
                detalle=f"El GL '{gl_candidato or 'vacío'}' no existe o está inactivo",
            )
        )
    else:
        gl_valido = gl_candidato

    # 4. Resolver cuenta contable por regla vigente de (sistema, concepto)
    regla_row = db.execute(
        text(
            """
            SELECT r.cuenta, c.vigente_desde AS cta_desde, c.vigente_hasta AS cta_hasta
            FROM mc.reglas_imputacion r
            INNER JOIN mc.cuentas c ON c.cuenta = r.cuenta
            WHERE r.sistema = :sistema
              AND r.concepto = :concepto
              AND r.vigente_desde <= :fecha
              AND (r.vigente_hasta IS NULL OR r.vigente_hasta >= :fecha)
            """
        ),
        {
            "sistema": sistema.strip().upper(),
            "concepto": renglon.concepto.strip().upper(),
            "fecha": fecha_efectiva,
        },
    ).first()

    cuenta_valida: str | None = None
    if not regla_row:
        faltantes.append(
            FaltanteItem(
                codigo="SIN_REGLA",
                detalle=f"No existe regla de imputación para ({sistema}, {renglon.concepto}) al {fecha_efectiva}",
            )
        )
    else:
        cta_vigente = regla_row.cta_desde <= fecha_efectiva and (
            regla_row.cta_hasta is None or regla_row.cta_hasta >= fecha_efectiva
        )
        if not cta_vigente:
            faltantes.append(
                FaltanteItem(
                    codigo="CUENTA_NO_VIGENTE",
                    detalle=f"La cuenta {regla_row.cuenta} asignada al concepto no está vigente al {fecha_efectiva}",
                )
            )
        else:
            cuenta_valida = regla_row.cuenta

    # 5. Armar respuesta final
    centro_info = None
    if centro_row and atributos_row:
        centro_info = CentroResueltoInfo(
            centro_id=centro_row.centro_id,
            nombre=centro_row.nombre,
            s21=s21_codigo,
            grupo=atributos_row.grupo,
        )

    if faltantes or not (arcs_codigo and atributos_row and gl_valido and cuenta_valida):
        return RenglonResolverOutput(
            ref=renglon.ref,
            cadena=None,
            segmentos=None,
            centro=centro_info,
            faltantes=faltantes,
        )

    segmentos = SegmentosCadena(
        libro=atributos_row.libro,
        compania=atributos_row.compania_codigo,
        arcs=arcs_codigo,
        cuenta=cuenta_valida,
        producto=gl_valido,
        canal=atributos_row.canal,
        proyecto=atributos_row.proyecto_omision,
    )

    cadena_str = (
        f"{segmentos.libro}-{segmentos.compania}-{segmentos.arcs}-"
        f"{segmentos.cuenta}-{segmentos.producto}-{segmentos.canal}-{segmentos.proyecto}"
    )

    return RenglonResolverOutput(
        ref=renglon.ref,
        cadena=cadena_str,
        segmentos=segmentos,
        centro=centro_info,
        faltantes=[],
    )


def resolver_lote_cadenas(
    db: Session,
    solicitud: ResolverCadenasRequest,
) -> ResolverCadenasResponse:
    version_maestros = obtener_version_actual_bd(db)

    rows_prod = db.execute(
        text("SELECT producto FROM mc.productos WHERE activo = 1")
    ).all()
    productos_activos = {r.producto.strip().upper() for r in rows_prod}

    resultados = [
        _resolver_renglon(db, solicitud.sistema, solicitud.fecha, renglon, productos_activos)
        for renglon in solicitud.renglones
    ]

    return ResolverCadenasResponse(
        version_maestros=version_maestros,
        renglones=resultados,
    )