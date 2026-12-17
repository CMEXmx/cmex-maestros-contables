-- ============================================================================
-- Procedimientos PATCH para el resto de catálogos (concurrencia + auditoría)
-- ============================================================================

CREATE OR ALTER PROCEDURE mc.usp_actualizar_grupo
    @codigo NVARCHAR(10),
    @nombre NVARCHAR(150) = NULL,
    @activo BIT = NULL,
    @version_esperada VARBINARY(8),
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF NOT EXISTS (SELECT 1 FROM mc.grupos WHERE grupo = @codigo)
        THROW 50404, N'Grupo no encontrado.', 1;

    UPDATE mc.grupos
    SET nombre = COALESCE(TRIM(@nombre), nombre),
        activo = COALESCE(@activo, activo),
        modificado_por = @usuario
    WHERE grupo = @codigo
      AND version = @version_esperada;

    IF @@ROWCOUNT = 0
        THROW 50412, N'El grupo fue modificado por otro usuario (ETag no coincide).', 1;

    SELECT grupo AS codigo, nombre, activo,
           LOWER(sys.fn_varbintohexstr(version)) AS version_hex
    FROM mc.grupos
    WHERE grupo = @codigo;
END
GO

CREATE OR ALTER PROCEDURE mc.usp_actualizar_canal
    @codigo NVARCHAR(10),
    @nombre NVARCHAR(150) = NULL,
    @activo BIT = NULL,
    @version_esperada VARBINARY(8),
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF NOT EXISTS (SELECT 1 FROM mc.canales WHERE canal = @codigo)
        THROW 50404, N'Canal no encontrado.', 1;

    UPDATE mc.canales
    SET nombre = COALESCE(TRIM(@nombre), nombre),
        activo = COALESCE(@activo, activo),
        modificado_por = @usuario
    WHERE canal = @codigo
      AND version = @version_esperada;

    IF @@ROWCOUNT = 0
        THROW 50412, N'El canal fue modificado por otro usuario (ETag no coincide).', 1;

    SELECT canal AS codigo, nombre, activo,
           LOWER(sys.fn_varbintohexstr(version)) AS version_hex
    FROM mc.canales
    WHERE canal = @codigo;
END
GO

CREATE OR ALTER PROCEDURE mc.usp_actualizar_proyecto
    @codigo NVARCHAR(20),
    @nombre NVARCHAR(150) = NULL,
    @activo BIT = NULL,
    @version_esperada VARBINARY(8),
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF NOT EXISTS (SELECT 1 FROM mc.proyectos WHERE proyecto = @codigo)
        THROW 50404, N'Proyecto no encontrado.', 1;

    UPDATE mc.proyectos
    SET nombre = COALESCE(TRIM(@nombre), nombre),
        activo = COALESCE(@activo, activo),
        modificado_por = @usuario
    WHERE proyecto = @codigo
      AND version = @version_esperada;

    IF @@ROWCOUNT = 0
        THROW 50412, N'El proyecto fue modificado por otro usuario (ETag no coincide).', 1;

    SELECT proyecto AS codigo, nombre, activo,
           LOWER(sys.fn_varbintohexstr(version)) AS version_hex
    FROM mc.proyectos
    WHERE proyecto = @codigo;
END
GO

CREATE OR ALTER PROCEDURE mc.usp_actualizar_compania
    @compania_id INT,
    @nombre NVARCHAR(150) = NULL,
    @activa BIT = NULL,
    @version_esperada VARBINARY(8),
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF NOT EXISTS (SELECT 1 FROM mc.companias WHERE compania_id = @compania_id)
        THROW 50404, N'Compañía no encontrada.', 1;

    UPDATE mc.companias
    SET nombre = COALESCE(TRIM(@nombre), nombre),
        activa = COALESCE(@activa, activa),
        modificado_por = @usuario
    WHERE compania_id = @compania_id
      AND version = @version_esperada;

    IF @@ROWCOUNT = 0
        THROW 50412, N'La compañía fue modificada por otro usuario (ETag no coincide).', 1;

    SELECT compania_id, libro, codigo, nombre, activa,
           LOWER(sys.fn_varbintohexstr(version)) AS version_hex
    FROM mc.companias
    WHERE compania_id = @compania_id;
END
GO

CREATE OR ALTER PROCEDURE mc.usp_actualizar_cuenta
    @cuenta NVARCHAR(20),
    @nombre NVARCHAR(150) = NULL,
    @vigente_desde DATE = NULL,
    @vigente_hasta DATE = NULL,
    @limpiar_vigente_hasta BIT = 0,
    @version_esperada VARBINARY(8),
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF NOT EXISTS (SELECT 1 FROM mc.cuentas WHERE cuenta = @cuenta)
        THROW 50404, N'Cuenta contable no encontrada.', 1;

    UPDATE mc.cuentas
    SET nombre = COALESCE(TRIM(@nombre), nombre),
        vigente_desde = COALESCE(@vigente_desde, vigente_desde),
        vigente_hasta = CASE
            WHEN @limpiar_vigente_hasta = 1 THEN NULL
            ELSE COALESCE(@vigente_hasta, vigente_hasta)
        END,
        modificado_por = @usuario
    WHERE cuenta = @cuenta
      AND version = @version_esperada;

    IF @@ROWCOUNT = 0
        THROW 50412, N'La cuenta fue modificada por otro usuario (ETag no coincide).', 1;

    SELECT cuenta, nombre, vigente_desde, vigente_hasta,
           LOWER(sys.fn_varbintohexstr(version)) AS version_hex
    FROM mc.cuentas
    WHERE cuenta = @cuenta;
END
GO

CREATE OR ALTER PROCEDURE mc.usp_actualizar_concepto
    @sistema NVARCHAR(20),
    @concepto NVARCHAR(30),
    @nombre NVARCHAR(150) = NULL,
    @activo BIT = NULL,
    @version_esperada VARBINARY(8),
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF NOT EXISTS (SELECT 1 FROM mc.conceptos WHERE sistema = @sistema AND concepto = @concepto)
        THROW 50404, N'Concepto no encontrado.', 1;

    UPDATE mc.conceptos
    SET nombre = COALESCE(TRIM(@nombre), nombre),
        activo = COALESCE(@activo, activo),
        modificado_por = @usuario
    WHERE sistema = @sistema
      AND concepto = @concepto
      AND version = @version_esperada;

    IF @@ROWCOUNT = 0
        THROW 50412, N'El concepto fue modificado por otro usuario (ETag no coincide).', 1;

    SELECT c.sistema, c.concepto, c.nombre, c.activo,
           r.cuenta AS cuenta_vigente, r.vigente_desde, r.vigente_hasta,
           CONVERT(VARCHAR(18), c.version, 1) AS version_hex
    FROM mc.conceptos c
    LEFT JOIN mc.reglas_imputacion r
           ON r.sistema = c.sistema
          AND r.concepto = c.concepto
          AND r.vigente_desde <= CAST(SYSUTCDATETIME() AS DATE)
          AND (r.vigente_hasta IS NULL OR r.vigente_hasta >= CAST(SYSUTCDATETIME() AS DATE))
    WHERE c.sistema = @sistema
      AND c.concepto = @concepto;
END
GO