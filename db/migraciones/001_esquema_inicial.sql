SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

IF SCHEMA_ID(N'mc') IS NULL
    EXEC(N'CREATE SCHEMA mc');
GO

IF SCHEMA_ID(N'carga') IS NULL
    EXEC(N'CREATE SCHEMA carga');
GO

-- ============================================================================
-- 1. CATÁLOGOS MAESTROS (SYSTEM-VERSIONED)
-- ============================================================================

IF OBJECT_ID(N'mc.companias', N'U') IS NULL
BEGIN
    CREATE TABLE mc.companias (
        compania_id    INT IDENTITY(1,1) NOT NULL,
        libro          NVARCHAR(10)      NOT NULL,
        codigo         NVARCHAR(10)      NOT NULL,
        nombre         NVARCHAR(150)     NOT NULL,
        activa         BIT               NOT NULL CONSTRAINT DF_companias_activa DEFAULT 1,
        modificado_por NVARCHAR(100)     NOT NULL,
        version        ROWVERSION        NOT NULL,
        sys_inicio     DATETIME2 GENERATED ALWAYS AS ROW START HIDDEN NOT NULL,
        sys_fin        DATETIME2 GENERATED ALWAYS AS ROW END   HIDDEN NOT NULL,
        PERIOD FOR SYSTEM_TIME (sys_inicio, sys_fin),
        CONSTRAINT PK_companias PRIMARY KEY CLUSTERED (compania_id),
        CONSTRAINT UQ_companias UNIQUE (libro, codigo)
    )
    WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = mc.companias_historial));
END
GO

IF OBJECT_ID(N'mc.grupos', N'U') IS NULL
BEGIN
    CREATE TABLE mc.grupos (
        grupo          NVARCHAR(10)  NOT NULL,
        nombre         NVARCHAR(150) NOT NULL,
        activo         BIT           NOT NULL CONSTRAINT DF_grupos_activo DEFAULT 1,
        modificado_por NVARCHAR(100) NOT NULL,
        version        ROWVERSION    NOT NULL,
        sys_inicio     DATETIME2 GENERATED ALWAYS AS ROW START HIDDEN NOT NULL,
        sys_fin        DATETIME2 GENERATED ALWAYS AS ROW END   HIDDEN NOT NULL,
        PERIOD FOR SYSTEM_TIME (sys_inicio, sys_fin),
        CONSTRAINT PK_grupos PRIMARY KEY CLUSTERED (grupo)
    )
    WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = mc.grupos_historial));
END
GO

IF OBJECT_ID(N'mc.canales', N'U') IS NULL
BEGIN
    CREATE TABLE mc.canales (
        canal          NVARCHAR(10)  NOT NULL,
        nombre         NVARCHAR(150) NOT NULL,
        activo         BIT           NOT NULL CONSTRAINT DF_canales_activo DEFAULT 1,
        modificado_por NVARCHAR(100) NOT NULL,
        version        ROWVERSION    NOT NULL,
        sys_inicio     DATETIME2 GENERATED ALWAYS AS ROW START HIDDEN NOT NULL,
        sys_fin        DATETIME2 GENERATED ALWAYS AS ROW END   HIDDEN NOT NULL,
        PERIOD FOR SYSTEM_TIME (sys_inicio, sys_fin),
        CONSTRAINT PK_canales PRIMARY KEY CLUSTERED (canal)
    )
    WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = mc.canales_historial));
END
GO

IF OBJECT_ID(N'mc.productos', N'U') IS NULL
BEGIN
    CREATE TABLE mc.productos (
        producto       NVARCHAR(10)  NOT NULL,
        nombre         NVARCHAR(150) NOT NULL,
        activo         BIT           NOT NULL CONSTRAINT DF_productos_activo DEFAULT 1,
        modificado_por NVARCHAR(100) NOT NULL,
        version        ROWVERSION    NOT NULL,
        sys_inicio     DATETIME2 GENERATED ALWAYS AS ROW START HIDDEN NOT NULL,
        sys_fin        DATETIME2 GENERATED ALWAYS AS ROW END   HIDDEN NOT NULL,
        PERIOD FOR SYSTEM_TIME (sys_inicio, sys_fin),
        CONSTRAINT PK_productos PRIMARY KEY CLUSTERED (producto)
    )
    WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = mc.productos_historial));
END
GO

IF OBJECT_ID(N'mc.proyectos', N'U') IS NULL
BEGIN
    CREATE TABLE mc.proyectos (
        proyecto       NVARCHAR(20)  NOT NULL,
        nombre         NVARCHAR(150) NOT NULL,
        activo         BIT           NOT NULL CONSTRAINT DF_proyectos_activo DEFAULT 1,
        modificado_por NVARCHAR(100) NOT NULL,
        version        ROWVERSION    NOT NULL,
        sys_inicio     DATETIME2 GENERATED ALWAYS AS ROW START HIDDEN NOT NULL,
        sys_fin        DATETIME2 GENERATED ALWAYS AS ROW END   HIDDEN NOT NULL,
        PERIOD FOR SYSTEM_TIME (sys_inicio, sys_fin),
        CONSTRAINT PK_proyectos PRIMARY KEY CLUSTERED (proyecto)
    )
    WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = mc.proyectos_historial));
END
GO

IF OBJECT_ID(N'mc.cuentas', N'U') IS NULL
BEGIN
    CREATE TABLE mc.cuentas (
        cuenta         NVARCHAR(20)  NOT NULL,
        nombre         NVARCHAR(150) NOT NULL,
        vigente_desde  DATE          NOT NULL,
        vigente_hasta  DATE          NULL,
        modificado_por NVARCHAR(100) NOT NULL,
        version        ROWVERSION    NOT NULL,
        sys_inicio     DATETIME2 GENERATED ALWAYS AS ROW START HIDDEN NOT NULL,
        sys_fin        DATETIME2 GENERATED ALWAYS AS ROW END   HIDDEN NOT NULL,
        PERIOD FOR SYSTEM_TIME (sys_inicio, sys_fin),
        CONSTRAINT PK_cuentas PRIMARY KEY CLUSTERED (cuenta),
        CONSTRAINT CK_cuentas_vig CHECK (vigente_hasta IS NULL OR vigente_hasta >= vigente_desde),
        CONSTRAINT CK_cuentas_formato CHECK (cuenta LIKE N'[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]')
    )
    WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = mc.cuentas_historial));
END
GO

IF OBJECT_ID(N'mc.conceptos', N'U') IS NULL
BEGIN
    CREATE TABLE mc.conceptos (
        sistema        NVARCHAR(20)  NOT NULL,
        concepto       NVARCHAR(30)  NOT NULL,
        nombre         NVARCHAR(150) NOT NULL,
        activo         BIT           NOT NULL CONSTRAINT DF_conceptos_activo DEFAULT 1,
        modificado_por NVARCHAR(100) NOT NULL,
        version        ROWVERSION    NOT NULL,
        sys_inicio     DATETIME2 GENERATED ALWAYS AS ROW START HIDDEN NOT NULL,
        sys_fin        DATETIME2 GENERATED ALWAYS AS ROW END   HIDDEN NOT NULL,
        PERIOD FOR SYSTEM_TIME (sys_inicio, sys_fin),
        CONSTRAINT PK_conceptos PRIMARY KEY CLUSTERED (sistema, concepto)
    )
    WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = mc.conceptos_historial));
END
GO

-- ============================================================================
-- 2. CENTROS Y MAPEO ORGANIZACIONAL (SYSTEM-VERSIONED)
-- ============================================================================

IF OBJECT_ID(N'mc.centros', N'U') IS NULL
BEGIN
    CREATE TABLE mc.centros (
        centro_id      INT IDENTITY(1,1) NOT NULL,
        nombre         NVARCHAR(150)     NOT NULL,
        activo         BIT               NOT NULL CONSTRAINT DF_centros_activo DEFAULT 1,
        modificado_por NVARCHAR(100)     NOT NULL,
        version        ROWVERSION        NOT NULL,
        sys_inicio     DATETIME2 GENERATED ALWAYS AS ROW START HIDDEN NOT NULL,
        sys_fin        DATETIME2 GENERATED ALWAYS AS ROW END   HIDDEN NOT NULL,
        PERIOD FOR SYSTEM_TIME (sys_inicio, sys_fin),
        CONSTRAINT PK_centros PRIMARY KEY CLUSTERED (centro_id)
    )
    WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = mc.centros_historial));
END
GO

IF OBJECT_ID(N'mc.centro_codigos', N'U') IS NULL
BEGIN
    CREATE TABLE mc.centro_codigos (
        centro_id      INT           NOT NULL,
        sistema        NVARCHAR(10)  NOT NULL,
        codigo         NVARCHAR(20)  NOT NULL,
        vigente_desde  DATE          NOT NULL,
        vigente_hasta  DATE          NULL,
        modificado_por NVARCHAR(100) NOT NULL,
        version        ROWVERSION    NOT NULL,
        sys_inicio     DATETIME2 GENERATED ALWAYS AS ROW START HIDDEN NOT NULL,
        sys_fin        DATETIME2 GENERATED ALWAYS AS ROW END   HIDDEN NOT NULL,
        PERIOD FOR SYSTEM_TIME (sys_inicio, sys_fin),
        CONSTRAINT PK_centro_codigos PRIMARY KEY CLUSTERED (centro_id, sistema, codigo, vigente_desde),
        CONSTRAINT FK_cc_centro FOREIGN KEY (centro_id) REFERENCES mc.centros (centro_id),
        CONSTRAINT CK_cc_sistema CHECK (sistema IN (N'S21', N'ARCS', N'EDM')),
        CONSTRAINT CK_cc_vig CHECK (vigente_hasta IS NULL OR vigente_hasta >= vigente_desde),
        CONSTRAINT CK_cc_formato_arcs CHECK (sistema <> N'ARCS' OR codigo LIKE N'[0-9][0-9][0-9][0-9][0-9][0-9]'),
        CONSTRAINT CK_cc_formato_s21 CHECK (sistema <> N'S21' OR codigo LIKE N'[A-Za-z0-9][A-Za-z0-9][A-Za-z0-9][A-Za-z0-9][A-Za-z0-9]')
    )
    WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = mc.centro_codigos_historial));

    -- ARCS y EDM vigentes deben ser únicos entre todos los centros; S21 puede repetirse
    CREATE UNIQUE INDEX UX_cc_arcs_edm_vigente
        ON mc.centro_codigos (sistema, codigo)
        WHERE vigente_hasta IS NULL AND sistema IN (N'ARCS', N'EDM');
END
GO

IF OBJECT_ID(N'mc.centro_atributos', N'U') IS NULL
BEGIN
    CREATE TABLE mc.centro_atributos (
        centro_id        INT           NOT NULL,
        vigente_desde    DATE          NOT NULL,
        vigente_hasta    DATE          NULL,
        grupo            NVARCHAR(10)  NOT NULL,
        compania_id      INT           NOT NULL,
        canal            NVARCHAR(10)  NOT NULL,
        producto_omision NVARCHAR(10)  NULL,
        proyecto_omision NVARCHAR(20)  NOT NULL,
        modificado_por   NVARCHAR(100) NOT NULL,
        version          ROWVERSION    NOT NULL,
        sys_inicio       DATETIME2 GENERATED ALWAYS AS ROW START HIDDEN NOT NULL,
        sys_fin          DATETIME2 GENERATED ALWAYS AS ROW END   HIDDEN NOT NULL,
        PERIOD FOR SYSTEM_TIME (sys_inicio, sys_fin),
        CONSTRAINT PK_centro_atributos PRIMARY KEY CLUSTERED (centro_id, vigente_desde),
        CONSTRAINT FK_ca_centro FOREIGN KEY (centro_id) REFERENCES mc.centros (centro_id),
        CONSTRAINT FK_ca_grupo FOREIGN KEY (grupo) REFERENCES mc.grupos (grupo),
        CONSTRAINT FK_ca_compania FOREIGN KEY (compania_id) REFERENCES mc.companias (compania_id),
        CONSTRAINT FK_ca_canal FOREIGN KEY (canal) REFERENCES mc.canales (canal),
        CONSTRAINT FK_ca_producto FOREIGN KEY (producto_omision) REFERENCES mc.productos (producto),
        CONSTRAINT FK_ca_proyecto FOREIGN KEY (proyecto_omision) REFERENCES mc.proyectos (proyecto),
        CONSTRAINT CK_ca_vig CHECK (vigente_hasta IS NULL OR vigente_hasta >= vigente_desde)
    )
    WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = mc.centro_atributos_historial));
END
GO

IF OBJECT_ID(N'mc.departamento_centro', N'U') IS NULL
BEGIN
    CREATE TABLE mc.departamento_centro (
        departamento_id INT           NOT NULL,
        vigente_desde   DATE          NOT NULL,
        vigente_hasta   DATE          NULL,
        s21             NVARCHAR(20)  NOT NULL,
        centro_id       INT           NOT NULL,
        modificado_por  NVARCHAR(100) NOT NULL,
        version         ROWVERSION    NOT NULL,
        sys_inicio      DATETIME2 GENERATED ALWAYS AS ROW START HIDDEN NOT NULL,
        sys_fin         DATETIME2 GENERATED ALWAYS AS ROW END   HIDDEN NOT NULL,
        PERIOD FOR SYSTEM_TIME (sys_inicio, sys_fin),
        CONSTRAINT PK_departamento_centro PRIMARY KEY CLUSTERED (departamento_id, vigente_desde),
        CONSTRAINT FK_dc_centro FOREIGN KEY (centro_id) REFERENCES mc.centros (centro_id),
        CONSTRAINT CK_dc_vig CHECK (vigente_hasta IS NULL OR vigente_hasta >= vigente_desde)
    )
    WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = mc.departamento_centro_historial));
END
GO

-- ============================================================================
-- 3. REGLAS Y CIERRES CONTABLES
-- ============================================================================

IF OBJECT_ID(N'mc.reglas_imputacion', N'U') IS NULL
BEGIN
    CREATE TABLE mc.reglas_imputacion (
        sistema        NVARCHAR(20)  NOT NULL,
        concepto       NVARCHAR(30)  NOT NULL,
        vigente_desde  DATE          NOT NULL,
        vigente_hasta  DATE          NULL,
        cuenta         NVARCHAR(20)  NOT NULL,
        modificado_por NVARCHAR(100) NOT NULL,
        version        ROWVERSION    NOT NULL,
        sys_inicio     DATETIME2 GENERATED ALWAYS AS ROW START HIDDEN NOT NULL,
        sys_fin        DATETIME2 GENERATED ALWAYS AS ROW END   HIDDEN NOT NULL,
        PERIOD FOR SYSTEM_TIME (sys_inicio, sys_fin),
        CONSTRAINT PK_reglas PRIMARY KEY CLUSTERED (sistema, concepto, vigente_desde),
        CONSTRAINT FK_reglas_concepto FOREIGN KEY (sistema, concepto) REFERENCES mc.conceptos (sistema, concepto),
        CONSTRAINT FK_reglas_cuenta FOREIGN KEY (cuenta) REFERENCES mc.cuentas (cuenta),
        CONSTRAINT CK_reglas_vig CHECK (vigente_hasta IS NULL OR vigente_hasta >= vigente_desde)
    )
    WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = mc.reglas_imputacion_historial));
END
GO

IF OBJECT_ID(N'mc.meses_cerrados', N'U') IS NULL
BEGIN
    CREATE TABLE mc.meses_cerrados (
        anio        SMALLINT      NOT NULL,
        mes         TINYINT       NOT NULL,
        cerrado_por NVARCHAR(100) NOT NULL,
        cerrado_en  DATETIME2     NOT NULL CONSTRAINT DF_meses_cerrados_en DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_meses_cerrados PRIMARY KEY CLUSTERED (anio, mes),
        CONSTRAINT CK_meses_cerrados_mes CHECK (mes BETWEEN 1 AND 12)
    );
END
GO

-- ============================================================================
-- 4. CONTROL DE CARGAS MASIVAS, STAGING E IDEMPOTENCIA
-- ============================================================================

IF OBJECT_ID(N'mc.cargas', N'U') IS NULL
BEGIN
    CREATE TABLE mc.cargas (
        carga_id          INT IDENTITY(1,1) NOT NULL,
        tipo              NVARCHAR(20)      NOT NULL,
        nombre_archivo    NVARCHAR(255)     NOT NULL,
        archivo_hash      CHAR(64)          NOT NULL,
        estado            NVARCHAR(20)      NOT NULL CONSTRAINT DF_cargas_estado DEFAULT N'PREVIA',
        filas_leidas      INT               NOT NULL DEFAULT 0,
        filas_agrega      INT               NOT NULL DEFAULT 0,
        filas_cambia      INT               NOT NULL DEFAULT 0,
        filas_rechazadas  INT               NOT NULL DEFAULT 0,
        creado_por        NVARCHAR(100)     NOT NULL,
        creado_en         DATETIME2         NOT NULL CONSTRAINT DF_cargas_creado_en DEFAULT SYSUTCDATETIME(),
        aplicado_por      NVARCHAR(100)     NULL,
        aplicado_en       DATETIME2         NULL,
        version           ROWVERSION        NOT NULL,
        CONSTRAINT PK_cargas PRIMARY KEY CLUSTERED (carga_id),
        CONSTRAINT CK_cargas_tipo CHECK (tipo IN (N'ESTRUCTURA', N'CUENTAS', N'MAPEO')),
        CONSTRAINT CK_cargas_estado CHECK (estado IN (N'PREVIA', N'APLICADA', N'DESCARTADA'))
    );
END
GO

IF OBJECT_ID(N'carga.estructura_staging', N'U') IS NULL
BEGIN
    CREATE TABLE carga.estructura_staging (
        staging_id       BIGINT IDENTITY(1,1) NOT NULL,
        carga_id         INT           NOT NULL,
        fila_excel       INT           NOT NULL,
        accion           NVARCHAR(15)  NOT NULL, -- AGREGA | CAMBIA | RECHAZADA
        motivo_rechazo   NVARCHAR(500) NULL,
        vigente_desde    DATE          NULL,
        nombre_centro    NVARCHAR(150) NULL,
        arcs             NVARCHAR(20)  NULL,
        s21              NVARCHAR(20)  NULL,
        edm              NVARCHAR(20)  NULL,
        grupo            NVARCHAR(10)  NULL,
        canal            NVARCHAR(10)  NULL,
        libro            NVARCHAR(10)  NULL,
        compania         NVARCHAR(10)  NULL,
        producto_omision NVARCHAR(10)  NULL,
        proyecto_omision NVARCHAR(20)  NULL,
        CONSTRAINT PK_estructura_staging PRIMARY KEY CLUSTERED (staging_id),
        CONSTRAINT FK_est_stg_carga FOREIGN KEY (carga_id) REFERENCES mc.cargas (carga_id)
    );
END
GO

IF OBJECT_ID(N'carga.cuentas_staging', N'U') IS NULL
BEGIN
    CREATE TABLE carga.cuentas_staging (
        staging_id     BIGINT IDENTITY(1,1) NOT NULL,
        carga_id       INT           NOT NULL,
        fila_excel     INT           NOT NULL,
        accion         NVARCHAR(15)  NOT NULL,
        motivo_rechazo NVARCHAR(500) NULL,
        vigente_desde  DATE          NULL,
        sistema        NVARCHAR(20)  NULL,
        concepto       NVARCHAR(30)  NULL,
        cuenta         NVARCHAR(20)  NULL,
        nombre_cuenta  NVARCHAR(150) NULL,
        CONSTRAINT PK_cuentas_staging PRIMARY KEY CLUSTERED (staging_id),
        CONSTRAINT FK_cta_stg_carga FOREIGN KEY (carga_id) REFERENCES mc.cargas (carga_id)
    );
END
GO

IF OBJECT_ID(N'carga.mapeo_staging', N'U') IS NULL
BEGIN
    CREATE TABLE carga.mapeo_staging (
        staging_id      BIGINT IDENTITY(1,1) NOT NULL,
        carga_id        INT           NOT NULL,
        fila_excel      INT           NOT NULL,
        accion          NVARCHAR(15)  NOT NULL,
        motivo_rechazo  NVARCHAR(500) NULL,
        vigente_desde   DATE          NULL,
        departamento_id INT           NULL,
        s21             NVARCHAR(20)  NULL,
        arcs            NVARCHAR(20)  NULL,
        centro_id       INT           NULL,
        CONSTRAINT PK_mapeo_staging PRIMARY KEY CLUSTERED (staging_id),
        CONSTRAINT FK_map_stg_carga FOREIGN KEY (carga_id) REFERENCES mc.cargas (carga_id)
    );
END
GO

IF OBJECT_ID(N'mc.idempotencia', N'U') IS NULL
BEGIN
    CREATE TABLE mc.idempotencia (
        llave          NVARCHAR(100) NOT NULL,
        consumidor     NVARCHAR(100) NOT NULL,
        ruta           NVARCHAR(200) NOT NULL,
        codigo_estado  SMALLINT      NOT NULL,
        respuesta_json NVARCHAR(MAX) NOT NULL,
        creado_en      DATETIME2     NOT NULL CONSTRAINT DF_idempotencia_en DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_idempotencia PRIMARY KEY CLUSTERED (llave, consumidor)
    );
END
GO