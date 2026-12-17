-- ============================================================================
-- Procedimientos para actualizar centro (nombre/activo) y cerrar excepción
-- de departamento_centro (concurrencia optimista + validación de mes abierto)
-- ============================================================================

CREATE OR ALTER PROCEDURE mc.usp_actualizar_centro
    @centro_id INT,
    @nombre NVARCHAR(150) = NULL,
    @activo BIT = NULL,
    @version_esperada VARBINARY(8),
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF NOT EXISTS (SELECT 1 FROM mc.centros WHERE centro_id = @centro_id)
        THROW 50404, N'Centro no encontrado.', 1;

    IF @nombre IS NOT NULL AND LEN(TRIM(@nombre)) = 0
        THROW 50400, N'El nombre del centro no puede estar vacío.', 1;

    UPDATE mc.centros
    SET nombre = COALESCE(TRIM(@nombre), nombre),
        activo = COALESCE(@activo, activo),
        modificado_por = @usuario
    WHERE centro_id = @centro_id
      AND version = @version_esperada;

    IF @@ROWCOUNT = 0
        THROW 50412, N'El centro fue modificado por otro usuario (ETag no coincide).', 1;

    SELECT centro_id, nombre, activo,
           CONVERT(VARCHAR(18), version, 1) AS version_hex
    FROM mc.centros
    WHERE centro_id = @centro_id;
END
GO

CREATE OR ALTER PROCEDURE mc.usp_cerrar_departamento_centro
    @departamento_id INT,
    @vigente_hasta DATE,
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    -- El día efectivo en que deja de aplicar la excepción es el siguiente a @vigente_hasta
    DECLARE @fecha_cierre DATE = DATEADD(DAY, 1, @vigente_hasta);
    EXEC mc.usp_validar_mes_abierto @fecha_cierre;

    DECLARE @vigente_desde_actual DATE;
    SELECT @vigente_desde_actual = vigente_desde
    FROM mc.departamento_centro
    WHERE departamento_id = @departamento_id
      AND vigente_hasta IS NULL;

    IF @vigente_desde_actual IS NULL
        THROW 50404, N'No existe una excepción abierta para el departamento indicado.', 1;

    IF @vigente_hasta < @vigente_desde_actual
        THROW 50409, N'La fecha de cierre es anterior al inicio de la vigencia actual.', 1;

    UPDATE mc.departamento_centro
    SET vigente_hasta = @vigente_hasta,
        modificado_por = @usuario
    WHERE departamento_id = @departamento_id
      AND vigente_hasta IS NULL
      AND vigente_desde <= @vigente_hasta;

    SELECT departamento_id, s21, centro_id, vigente_desde, vigente_hasta
    FROM mc.departamento_centro
    WHERE departamento_id = @departamento_id
      AND vigente_desde = @vigente_desde_actual;
END
GO
