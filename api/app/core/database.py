from collections.abc import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from app.core.config import settings

engine = create_engine(
    settings.sqlalchemy_database_uri,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    fast_executemany=True,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def bytes_a_version_hex(valor: bytes | None) -> str:
    if not valor:
        return "0x0000000000000000"
    return "0x" + valor.hex().upper().zfill(16)


def version_hex_a_bytes(valor_hex: str) -> bytes:
    limpio = valor_hex.strip().strip('"')
    if limpio.startswith(("0x", "0X")):
        limpio = limpio[2:]
    return bytes.fromhex(limpio.zfill(16))


def obtener_version_actual_bd(db: Session) -> str:
    row = db.execute(text("SELECT CONVERT(VARCHAR(18), @@DBTS, 1) AS version_actual")).first()
    return row.version_actual if row and row.version_actual else "0x0000000000000000"