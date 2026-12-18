-- repetible: solo CREATE OR ALTER de procedimientos; db-init lo vuelve a correr cuando cambia.
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

-- ============================================================================
-- Helper interno: Validar que una fecha no pertenezca a un mes cerrado
-- ============================================================================
CREATE OR ALTER PROCEDURE mc.usp_validar_mes_abierto
    @fecha DATE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (
        SELECT 1
        FROM mc.meses_cerrados
        WHERE anio = YEAR(@fecha) AND mes = MONTH(@fecha)
    )
    BEGIN
        DECLARE @msg NVARCHAR(300) = FORMATMESSAGE(
            N'No se aceptan cambios con vigencia en %04d-%02d: el mes está cerrado.',
            YEAR(@fecha), MONTH(@fecha)
        );
        THROW 50409, @msg, 1;
    END
END
GO

-- ============================================================================
-- 1. Cerrar un mes contable
-- ============================================================================
CREATE OR ALTER PROCEDURE mc.usp_cerrar_mes
    @anio SMALLINT,
    @mes TINYINT,
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF EXISTS (SELECT 1 FROM mc.meses_cerrados WHERE anio = @anio AND mes = @mes)
        THROW 50409, N'El mes indicado ya se encuentra cerrado.', 1;

    INSERT INTO mc.meses_cerrados (anio, mes, cerrado_por)
    VALUES (@anio, @mes, @usuario);

    SELECT anio, mes, cerrado_por, cerrado_en
    FROM mc.meses_cerrados
    WHERE anio = @anio AND mes = @mes;
END
GO

-- ============================================================================
-- 2. Alta y actualización de Productos (GL)
-- ============================================================================
CREATE OR ALTER PROCEDURE mc.usp_crear_producto
    @codigo NVARCHAR(10),
    @nombre NVARCHAR(150),
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF EXISTS (SELECT 1 FROM mc.productos WHERE producto = @codigo)
        THROW 50409, N'El código de producto (GL) ya existe.', 1;

    INSERT INTO mc.productos (producto, nombre, activo, modificado_por)
    VALUES (UPPER(TRIM(@codigo)), TRIM(@nombre), 1, @usuario);

    SELECT producto AS codigo, nombre, activo,
           LOWER(sys.fn_varbintohexstr(version)) AS version_hex
    FROM mc.productos
    WHERE producto = UPPER(TRIM(@codigo));
END
GO

CREATE OR ALTER PROCEDURE mc.usp_actualizar_producto
    @codigo NVARCHAR(10),
    @nombre NVARCHAR(150) = NULL,
    @activo BIT = NULL,
    @version_esperada VARBINARY(8),
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF NOT EXISTS (SELECT 1 FROM mc.productos WHERE producto = @codigo)
        THROW 50404, N'Producto (GL) no encontrado.', 1;

    UPDATE mc.productos
    SET nombre = COALESCE(TRIM(@nombre), nombre),
        activo = COALESCE(@activo, activo),
        modificado_por = @usuario
    WHERE producto = @codigo
      AND version = @version_esperada;

    IF @@ROWCOUNT = 0
        THROW 50412, N'El producto fue modificado por otro usuario (ETag no coincide).', 1;

    SELECT producto AS codigo, nombre, activo,
           LOWER(sys.fn_varbintohexstr(version)) AS version_hex
    FROM mc.productos
    WHERE producto = @codigo;
END
GO

-- ============================================================================
-- 3. Alta de Centro con su vigencia inicial
-- ============================================================================
CREATE OR ALTER PROCEDURE mc.usp_crear_centro
    @nombre NVARCHAR(150),
    @vigente_desde DATE,
    @arcs NVARCHAR(20),
    @s21 NVARCHAR(20) = NULL,
    @edm NVARCHAR(20) = NULL,
    @grupo NVARCHAR(10),
    @compania_id INT,
    @canal NVARCHAR(10),
    @producto_omision NVARCHAR(10) = NULL,
    @proyecto_omision NVARCHAR(20),
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    EXEC mc.usp_validar_mes_abierto @vigente_desde;

    BEGIN TRANSACTION;
        INSERT INTO mc.centros (nombre, activo, modificado_por)
        VALUES (TRIM(@nombre), 1, @usuario);

        DECLARE @nuevo_centro_id INT = SCOPE_IDENTITY();

        INSERT INTO mc.centro_codigos (centro_id, sistema, codigo, vigente_desde, vigente_hasta, modificado_por)
        VALUES (@nuevo_centro_id, N'ARCS', TRIM(@arcs), @vigente_desde, NULL, @usuario);

        IF @s21 IS NOT NULL AND LEN(TRIM(@s21)) > 0
            INSERT INTO mc.centro_codigos (centro_id, sistema, codigo, vigente_desde, vigente_hasta, modificado_por)
            VALUES (@nuevo_centro_id, N'S21', UPPER(TRIM(@s21)), @vigente_desde, NULL, @usuario);

        IF @edm IS NOT NULL AND LEN(TRIM(@edm)) > 0
            INSERT INTO mc.centro_codigos (centro_id, sistema, codigo, vigente_desde, vigente_hasta, modificado_por)
            VALUES (@nuevo_centro_id, N'EDM', TRIM(@edm), @vigente_desde, NULL, @usuario);

        INSERT INTO mc.centro_atributos (
            centro_id, vigente_desde, vigente_hasta, grupo, compania_id,
            canal, producto_omision, proyecto_omision, modificado_por
        )
        VALUES (
            @nuevo_centro_id, @vigente_desde, NULL, @grupo, @compania_id,
            @canal, @producto_omision, @proyecto_omision, @usuario
        );
    COMMIT TRANSACTION;

    SELECT @nuevo_centro_id AS centro_id;
END
GO

-- ============================================================================
-- 4. Registrar nueva vigencia en un Centro existente (cierra la anterior)
-- ============================================================================
CREATE OR ALTER PROCEDURE mc.usp_registrar_vigencia_centro
    @centro_id INT,
    @vigente_desde DATE,
    @arcs NVARCHAR(20) = NULL,
    @s21 NVARCHAR(20) = NULL,
    @edm NVARCHAR(20) = NULL,
    @grupo NVARCHAR(10) = NULL,
    @compania_id INT = NULL,
    @canal NVARCHAR(10) = NULL,
    @producto_omision NVARCHAR(10) = NULL,
    @proyecto_omision NVARCHAR(20) = NULL,
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF NOT EXISTS (SELECT 1 FROM mc.centros WHERE centro_id = @centro_id)
        THROW 50404, N'Centro no encontrado.', 1;

    EXEC mc.usp_validar_mes_abierto @vigente_desde;

    BEGIN TRANSACTION;
        -- Actualizar ARCS si se proporcionó
        IF @arcs IS NOT NULL
        BEGIN
            IF EXISTS (SELECT 1 FROM mc.centro_codigos WHERE centro_id = @centro_id AND sistema = N'ARCS' AND vigente_desde >= @vigente_desde)
                THROW 50409, N'Ya existe una vigencia de ARCS igual o posterior a la fecha indicada.', 1;

            UPDATE mc.centro_codigos
            SET vigente_hasta = DATEADD(DAY, -1, @vigente_desde),
                modificado_por = @usuario
            WHERE centro_id = @centro_id AND sistema = N'ARCS' AND vigente_hasta IS NULL;

            INSERT INTO mc.centro_codigos (centro_id, sistema, codigo, vigente_desde, vigente_hasta, modificado_por)
            VALUES (@centro_id, N'ARCS', TRIM(@arcs), @vigente_desde, NULL, @usuario);
        END

        -- Actualizar S21 si se proporcionó
        IF @s21 IS NOT NULL
        BEGIN
            IF EXISTS (SELECT 1 FROM mc.centro_codigos WHERE centro_id = @centro_id AND sistema = N'S21' AND vigente_desde >= @vigente_desde)
                THROW 50409, N'Ya existe una vigencia de S21 igual o posterior a la fecha indicada.', 1;

            UPDATE mc.centro_codigos
            SET vigente_hasta = DATEADD(DAY, -1, @vigente_desde),
                modificado_por = @usuario
            WHERE centro_id = @centro_id AND sistema = N'S21' AND vigente_hasta IS NULL;

            INSERT INTO mc.centro_codigos (centro_id, sistema, codigo, vigente_desde, vigente_hasta, modificado_por)
            VALUES (@centro_id, N'S21', UPPER(TRIM(@s21)), @vigente_desde, NULL, @usuario);
        END

        -- Actualizar EDM si se proporcionó
        IF @edm IS NOT NULL
        BEGIN
            IF EXISTS (SELECT 1 FROM mc.centro_codigos WHERE centro_id = @centro_id AND sistema = N'EDM' AND vigente_desde >= @vigente_desde)
                THROW 50409, N'Ya existe una vigencia de EDM igual o posterior a la fecha indicada.', 1;

            UPDATE mc.centro_codigos
            SET vigente_hasta = DATEADD(DAY, -1, @vigente_desde),
                modificado_por = @usuario
            WHERE centro_id = @centro_id AND sistema = N'EDM' AND vigente_hasta IS NULL;

            INSERT INTO mc.centro_codigos (centro_id, sistema, codigo, vigente_desde, vigente_hasta, modificado_por)
            VALUES (@centro_id, N'EDM', TRIM(@edm), @vigente_desde, NULL, @usuario);
        END

        -- Actualizar atributos si al menos uno fue proporcionado
        IF @grupo IS NOT NULL OR @compania_id IS NOT NULL OR @canal IS NOT NULL
           OR @producto_omision IS NOT NULL OR @proyecto_omision IS NOT NULL
        BEGIN
            IF EXISTS (SELECT 1 FROM mc.centro_atributos WHERE centro_id = @centro_id AND vigente_desde >= @vigente_desde)
                THROW 50409, N'Ya existe una vigencia de atributos igual o posterior a la fecha indicada.', 1;

            DECLARE @act_grupo NVARCHAR(10), @act_compania INT, @act_canal NVARCHAR(10),
                    @act_prod NVARCHAR(10), @act_proy NVARCHAR(20);

            SELECT TOP 1
                @act_grupo = grupo,
                @act_compania = compania_id,
                @act_canal = canal,
                @act_prod = producto_omision,
                @act_proy = proyecto_omision
            FROM mc.centro_atributos
            WHERE centro_id = @centro_id AND vigente_hasta IS NULL;

            UPDATE mc.centro_atributos
            SET vigente_hasta = DATEADD(DAY, -1, @vigente_desde),
                modificado_por = @usuario
            WHERE centro_id = @centro_id AND vigente_hasta IS NULL;

            INSERT INTO mc.centro_atributos (
                centro_id, vigente_desde, vigente_hasta, grupo, compania_id,
                canal, producto_omision, proyecto_omision, modificado_por
            )
            VALUES (
                @centro_id, @vigente_desde, NULL,
                COALESCE(@grupo, @act_grupo),
                COALESCE(@compania_id, @act_compania),
                COALESCE(@canal, @act_canal),
                COALESCE(@producto_omision, @act_prod),
                COALESCE(@proyecto_omision, @act_proy),
                @usuario
            );
        END

        -- Actualizar version del centro padre para sincronización
        UPDATE mc.centros SET modificado_por = @usuario WHERE centro_id = @centro_id;
    COMMIT TRANSACTION;
END
GO

-- ============================================================================
-- 5. Registrar nueva vigencia de Departamento -> Centro
-- ============================================================================
CREATE OR ALTER PROCEDURE mc.usp_registrar_departamento_centro
    @departamento_id INT,
    @s21 NVARCHAR(20),
    @centro_id INT,
    @vigente_desde DATE,
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    EXEC mc.usp_validar_mes_abierto @vigente_desde;

    IF NOT EXISTS (SELECT 1 FROM mc.centros WHERE centro_id = @centro_id AND activo = 1)
        THROW 50400, N'El centro indicado no existe o está inactivo.', 1;

    IF EXISTS (SELECT 1 FROM mc.departamento_centro WHERE departamento_id = @departamento_id AND vigente_desde >= @vigente_desde)
        THROW 50409, N'Ya existe un mapeo vigente igual o posterior a la fecha indicada.', 1;

    BEGIN TRANSACTION;
        UPDATE mc.departamento_centro
        SET vigente_hasta = DATEADD(DAY, -1, @vigente_desde),
            modificado_por = @usuario
        WHERE departamento_id = @departamento_id AND vigente_hasta IS NULL;

        INSERT INTO mc.departamento_centro (departamento_id, vigente_desde, vigente_hasta, s21, centro_id, modificado_por)
        VALUES (@departamento_id, @vigente_desde, NULL, UPPER(TRIM(@s21)), @centro_id, @usuario);
    COMMIT TRANSACTION;

    SELECT departamento_id, s21, centro_id, vigente_desde, vigente_hasta
    FROM mc.departamento_centro
    WHERE departamento_id = @departamento_id AND vigente_desde = @vigente_desde;
END
GO

-- ============================================================================
-- 6. Registrar nueva vigencia de Regla de Imputación
-- ============================================================================
CREATE OR ALTER PROCEDURE mc.usp_registrar_regla_imputacion
    @sistema NVARCHAR(20),
    @concepto NVARCHAR(30),
    @cuenta NVARCHAR(20),
    @vigente_desde DATE,
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    EXEC mc.usp_validar_mes_abierto @vigente_desde;

    IF NOT EXISTS (SELECT 1 FROM mc.conceptos WHERE sistema = @sistema AND concepto = @concepto AND activo = 1)
        THROW 50400, N'El concepto indicado no existe o está inactivo.', 1;

    IF NOT EXISTS (
        SELECT 1 FROM mc.cuentas
        WHERE cuenta = @cuenta
          AND vigente_desde <= @vigente_desde
          AND (vigente_hasta IS NULL OR vigente_hasta >= @vigente_desde)
    )
        THROW 50400, N'La cuenta contable no existe o no está vigente en la fecha indicada.', 1;

    IF EXISTS (
        SELECT 1 FROM mc.reglas_imputacion
        WHERE sistema = @sistema AND concepto = @concepto AND vigente_desde >= @vigente_desde
    )
        THROW 50409, N'Ya existe una regla con vigencia igual o posterior a la fecha indicada.', 1;

    BEGIN TRANSACTION;
        UPDATE mc.reglas_imputacion
        SET vigente_hasta = DATEADD(DAY, -1, @vigente_desde),
            modificado_por = @usuario
        WHERE sistema = @sistema AND concepto = @concepto AND vigente_hasta IS NULL;

        INSERT INTO mc.reglas_imputacion (sistema, concepto, vigente_desde, vigente_hasta, cuenta, modificado_por)
        VALUES (@sistema, @concepto, @vigente_desde, NULL, @cuenta, @usuario);
    COMMIT TRANSACTION;
END
GO

-- ============================================================================
-- 7. Control de Cargas Masivas (Crear cabecera y Aplicar transaccionalmente)
-- ============================================================================
CREATE OR ALTER PROCEDURE mc.usp_registrar_carga_cabecera
    @tipo NVARCHAR(20),
    @nombre_archivo NVARCHAR(255),
    @archivo_hash CHAR(64),
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    INSERT INTO mc.cargas (tipo, nombre_archivo, archivo_hash, estado, creado_por)
    VALUES (@tipo, @nombre_archivo, @archivo_hash, N'PREVIA', @usuario);

    SELECT SCOPE_IDENTITY() AS carga_id;
END
GO

CREATE OR ALTER PROCEDURE mc.usp_actualizar_resumen_carga
    @carga_id INT,
    @leidas INT,
    @agrega INT,
    @cambia INT,
    @rechazadas INT
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE mc.cargas
    SET filas_leidas = @leidas,
        filas_agrega = @agrega,
        filas_cambia = @cambia,
        filas_rechazadas = @rechazadas
    WHERE carga_id = @carga_id;
END
GO

CREATE OR ALTER PROCEDURE mc.usp_aplicar_carga
    @carga_id INT,
    @version_esperada VARBINARY(8),
    @usuario NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @tipo NVARCHAR(20), @estado NVARCHAR(20), @rechazadas INT;

    SELECT @tipo = tipo, @estado = estado, @rechazadas = filas_rechazadas
    FROM mc.cargas
    WHERE carga_id = @carga_id AND version = @version_esperada;

    IF @tipo IS NULL
        THROW 50412, N'La carga no existe o su ETag no coincide.', 1;

    IF @estado <> N'PREVIA'
        THROW 50409, N'Solo se pueden aplicar cargas en estado PREVIA.', 1;

    IF @rechazadas > 0
        THROW 50409, N'No se puede aplicar una carga que contiene filas rechazadas.', 1;

    BEGIN TRANSACTION;
        IF @tipo = N'CUENTAS'
        BEGIN
            DECLARE @v_desde DATE, @sis NVARCHAR(20), @conc NVARCHAR(30), @cta NVARCHAR(20), @nom_cta NVARCHAR(150);
            DECLARE cur_cta CURSOR LOCAL FAST_FORWARD FOR
                SELECT vigente_desde, sistema, concepto, cuenta, nombre_cuenta
                FROM carga.cuentas_staging
                WHERE carga_id = @carga_id AND accion IN (N'AGREGA', N'CAMBIA');

            OPEN cur_cta;
            FETCH NEXT FROM cur_cta INTO @v_desde, @sis, @conc, @cta, @nom_cta;
            WHILE @@FETCH_STATUS = 0
            BEGIN
                IF NOT EXISTS (SELECT 1 FROM mc.cuentas WHERE cuenta = @cta)
                    INSERT INTO mc.cuentas (cuenta, nombre, vigente_desde, vigente_hasta, modificado_por)
                    VALUES (@cta, COALESCE(@nom_cta, @cta), @v_desde, NULL, @usuario);

                IF NOT EXISTS (SELECT 1 FROM mc.conceptos WHERE sistema = @sis AND concepto = @conc)
                    INSERT INTO mc.conceptos (sistema, concepto, nombre, activo, modificado_por)
                    VALUES (@sis, @conc, @conc, 1, @usuario);

                EXEC mc.usp_registrar_regla_imputacion @sis, @conc, @cta, @v_desde, @usuario;
                FETCH NEXT FROM cur_cta INTO @v_desde, @sis, @conc, @cta, @nom_cta;
            END
            CLOSE cur_cta;
            DEALLOCATE cur_cta;
        END
        ELSE IF @tipo = N'MAPEO'
        BEGIN
            DECLARE @m_desde DATE, @dep_id INT, @m_s21 NVARCHAR(20), @m_cid INT;
            DECLARE cur_map CURSOR LOCAL FAST_FORWARD FOR
                SELECT vigente_desde, departamento_id, s21, centro_id
                FROM carga.mapeo_staging
                WHERE carga_id = @carga_id AND accion IN (N'AGREGA', N'CAMBIA');

            OPEN cur_map;
            FETCH NEXT FROM cur_map INTO @m_desde, @dep_id, @m_s21, @m_cid;
            WHILE @@FETCH_STATUS = 0
            BEGIN
                EXEC mc.usp_registrar_departamento_centro @dep_id, @m_s21, @m_cid, @m_desde, @usuario;
                FETCH NEXT FROM cur_map INTO @m_desde, @dep_id, @m_s21, @m_cid;
            END
            CLOSE cur_map;
            DEALLOCATE cur_map;
        END
        ELSE IF @tipo = N'ESTRUCTURA'
        BEGIN
            DECLARE @e_desde DATE, @e_nom NVARCHAR(150), @e_arcs NVARCHAR(20), @e_s21 NVARCHAR(20),
                    @e_edm NVARCHAR(20), @e_grp NVARCHAR(10), @e_can NVARCHAR(10), @e_lib NVARCHAR(10),
                    @e_comp NVARCHAR(10), @e_prod NVARCHAR(10), @e_proy NVARCHAR(20), @cid_existente INT, @comp_id INT;

            DECLARE cur_est CURSOR LOCAL FAST_FORWARD FOR
                SELECT vigente_desde, nombre_centro, arcs, s21, edm, grupo, canal, libro, compania, producto_omision, proyecto_omision
                FROM carga.estructura_staging
                WHERE carga_id = @carga_id AND accion IN (N'AGREGA', N'CAMBIA');

            OPEN cur_est;
            FETCH NEXT FROM cur_est INTO @e_desde, @e_nom, @e_arcs, @e_s21, @e_edm, @e_grp, @e_can, @e_lib, @e_comp, @e_prod, @e_proy;
            WHILE @@FETCH_STATUS = 0
            BEGIN
                SELECT @comp_id = compania_id FROM mc.companias WHERE libro = @e_lib AND codigo = @e_comp;
                SELECT TOP 1 @cid_existente = centro_id
                FROM mc.centro_codigos
                WHERE sistema = N'ARCS' AND codigo = @e_arcs AND vigente_hasta IS NULL;

                IF @cid_existente IS NULL
                BEGIN
                    EXEC mc.usp_crear_centro
                        @e_nom, @e_desde, @e_arcs, @e_s21, @e_edm, @e_grp,
                        @comp_id, @e_can, @e_prod, @e_proy, @usuario;
                END
                ELSE
                BEGIN
                    UPDATE mc.centros SET nombre = @e_nom, modificado_por = @usuario WHERE centro_id = @cid_existente;
                    EXEC mc.usp_registrar_vigencia_centro
                        @cid_existente, @e_desde, NULL, @e_s21, @e_edm, @e_grp,
                        @comp_id, @e_can, @e_prod, @e_proy, @usuario;
                END

                SET @cid_existente = NULL;
                FETCH NEXT FROM cur_est INTO @e_desde, @e_nom, @e_arcs, @e_s21, @e_edm, @e_grp, @e_can, @e_lib, @e_comp, @e_prod, @e_proy;
            END
            CLOSE cur_est;
            DEALLOCATE cur_est;
        END

        UPDATE mc.cargas
        SET estado = N'APLICADA',
            aplicado_por = @usuario,
            aplicado_en = SYSUTCDATETIME()
        WHERE carga_id = @carga_id;
    COMMIT TRANSACTION;
END
GO