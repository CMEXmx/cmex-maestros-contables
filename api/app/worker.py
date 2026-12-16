import json
import logging
import smtplib
import time
from datetime import datetime, timezone
from email.message import EmailMessage
from app.core.config import settings
from app.core.database import SessionLocal
from app.modulos.huecos.service import detectar_huecos

logger = logging.getLogger("maestros.worker")
logging.basicConfig(level=logging.INFO, format="%(message)s")

INTERVALO_SEGUNDOS = 86400  # 24 horas


def enviar_alerta_smtp(asunto: str, cuerpo: str) -> None:
    if not settings.aviso_huecos_para:
        return

    msg = EmailMessage()
    msg["Subject"] = asunto
    msg["From"] = "noreply-maestros@cmex.canon.com"
    msg["To"] = settings.aviso_huecos_para
    msg.set_content(cuerpo)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        smtp.send_message(msg)


def ejecutar_revision_diaria() -> None:
    db = SessionLocal()
    try:
        huecos = detectar_huecos(db)
        total = huecos.total_huecos
        logger.info(
            json.dumps(
                {
                    "evento": "revision_huecos_completada",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "total_huecos": total,
                    "deptos_sin_centro": len(huecos.departamentos_sin_centro),
                    "centros_sin_arcs": len(huecos.centros_sin_arcs),
                    "centros_sin_atributos": len(huecos.centros_sin_atributos),
                    "conceptos_sin_regla": len(huecos.conceptos_sin_regla),
                },
                ensure_ascii=False,
            )
        )

        if total > 0 and settings.aviso_huecos_para:
            lineas = [
                f"Se detectaron {total} huecos pendientes en Maestros Contables:",
                f"- Departamentos activos sin centro: {len(huecos.departamentos_sin_centro)}",
                f"- Centros sin código ARCS vigente: {len(huecos.centros_sin_arcs)}",
                f"- Centros sin atributos vigentes: {len(huecos.centros_sin_atributos)}",
                f"- Conceptos activos sin regla de imputación: {len(huecos.conceptos_sin_regla)}",
                "",
                "Consulte GET /v1/huecos para obtener el detalle completo.",
            ]
            enviar_alerta_smtp(
                asunto=f"[Maestros Contables] {total} huecos pendientes de configuración",
                cuerpo="\n".join(lineas),
            )
    except Exception as exc:
        logger.error(
            json.dumps(
                {"evento": "error_revision_huecos", "detalle": str(exc)},
                ensure_ascii=False,
            )
        )
    finally:
        db.close()


if __name__ == "__main__":
    logger.info(json.dumps({"evento": "worker_iniciado"}))
    while True:
        ejecutar_revision_diaria()
        time.sleep(INTERVALO_SEGUNDOS)