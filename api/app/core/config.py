from urllib.parse import quote_plus
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    mc_version: str = "dev"
    entorno: str = "desarrollo"  # desarrollo | qa | produccion

    # Base de datos SQL Server
    db_host: str = "db"
    db_port: int = 1433
    db_name: str = "cmex_maestros_contables"
    app_db_user: str = "svc_maestros_api"
    app_db_password: str = ""
    db_encrypt: bool = False

    # Seguridad y autenticación
    auth_modo: str = "llave"  # entra | llave
    entra_tenant_id: str = ""
    entra_api_audience: str = "api://maestros-contables"
    api_llaves_hash: str = ""
    cors_origenes: str = ""
    limite_peticiones_min: int = 600

    # Integraciones y alertas
    employee_db_url: str = ""
    smtp_host: str = "localhost"
    smtp_port: int = 25
    aviso_huecos_para: str = ""

    @property
    def sqlalchemy_database_uri(self) -> str:
        encrypt = "yes" if self.db_encrypt else "no"
        trust_cert = "no" if self.db_encrypt else "yes"
        odbc_str = (
            f"DRIVER={{ODBC Driver 18 for SQL Server}};"
            f"SERVER={self.db_host},{self.db_port};"
            f"DATABASE={self.db_name};"
            f"UID={self.app_db_user};"
            f"PWD={self.app_db_password};"
            f"Encrypt={encrypt};"
            f"TrustServerCertificate={trust_cert};"
        )
        return f"mssql+pyodbc:///?odbc_connect={quote_plus(odbc_str)}"


settings = Settings()