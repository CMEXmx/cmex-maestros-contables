SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

-- Compañías
IF NOT EXISTS (SELECT 1 FROM mc.companias WHERE libro = N'ACU' AND codigo = N'041')
    INSERT INTO mc.companias (libro, codigo, nombre, activa, modificado_por)
    VALUES (N'ACU', N'041', N'Canon Mexicana S. de R.L. de C.V.', 1, N'semilla');

-- Grupos
MERGE mc.grupos AS target
USING (VALUES
    (N'ADM',  N'Administración'),
    (N'BICG', N'Business Imaging & Communication Group'),
    (N'ITCG', N'Information Technology & Communication Group')
) AS source (grupo, nombre)
ON target.grupo = source.grupo
WHEN NOT MATCHED THEN
    INSERT (grupo, nombre, activo, modificado_por) VALUES (source.grupo, source.nombre, 1, N'semilla');

-- Canales
MERGE mc.canales AS target
USING (VALUES
    (N'999', N'ADMIN'),
    (N'998', N'ADMIN BICG'),
    (N'996', N'ADMIN ITCG'),
    (N'161', N'PPS Sales')
) AS source (canal, nombre)
ON target.canal = source.canal
WHEN NOT MATCHED THEN
    INSERT (canal, nombre, activo, modificado_por) VALUES (source.canal, source.nombre, 1, N'semilla');

-- Productos (GL)
MERGE mc.productos AS target
USING (VALUES
    (N'ZZ', N'Sin línea de producto / Administración'),
    (N'YI', N'Línea YI'),
    (N'DH', N'Línea DH'),
    (N'SK', N'Línea SK'),
    (N'SA', N'Línea SA'),
    (N'5A', N'Línea 5A'),
    (N'6A', N'Línea 6A')
) AS source (producto, nombre)
ON target.producto = source.producto
WHEN NOT MATCHED THEN
    INSERT (producto, nombre, activo, modificado_por) VALUES (source.producto, source.nombre, 1, N'semilla');

-- Proyectos
IF NOT EXISTS (SELECT 1 FROM mc.proyectos WHERE proyecto = N'000-0000-000')
    INSERT INTO mc.proyectos (proyecto, nombre, activo, modificado_por)
    VALUES (N'000-0000-000', N'Sin Proyecto', 1, N'semilla');

-- Cuentas
MERGE mc.cuentas AS target
USING (VALUES
    (N'63101002', N'Boletos de Avión',      '2026-01-01'),
    (N'63102001', N'Hospedaje y Hotel',     '2026-01-01'),
    (N'63104001', N'Renta de Auto',         '2026-01-01'),
    (N'63109002', N'Cuotas y Fees Agencia', '2026-01-01')
) AS source (cuenta, nombre, vigente_desde)
ON target.cuenta = source.cuenta
WHEN NOT MATCHED THEN
    INSERT (cuenta, nombre, vigente_desde, vigente_hasta, modificado_por)
    VALUES (source.cuenta, source.nombre, source.vigente_desde, NULL, N'semilla');

-- Conceptos BT
MERGE mc.conceptos AS target
USING (VALUES
    (N'BT', N'VUELO',           N'Boleto de avión'),
    (N'BT', N'HOTEL',           N'Hospedaje'),
    (N'BT', N'AUTO',            N'Renta de automóvil'),
    (N'BT', N'AUTOBUS',         N'Transporte terrestre'),
    (N'BT', N'FEE_AGENCIA',     N'Fee de agencia de viajes'),
    (N'BT', N'FEE_AEREO',       N'Fee aéreo'),
    (N'BT', N'BAG_UP',          N'Equipaje / ascenso'),
    (N'BT', N'SERV_ADIC_AEREO', N'Servicios adicionales aéreos')
) AS source (sistema, concepto, nombre)
ON target.sistema = source.sistema AND target.concepto = source.concepto
WHEN NOT MATCHED THEN
    INSERT (sistema, concepto, nombre, activo, modificado_por)
    VALUES (source.sistema, source.concepto, source.nombre, 1, N'semilla');

-- Reglas de imputación vigentes en 2026
MERGE mc.reglas_imputacion AS target
USING (VALUES
    (N'BT', N'VUELO',       '2026-01-01', N'63101002'),
    (N'BT', N'HOTEL',       '2026-01-01', N'63102001'),
    (N'BT', N'AUTO',        '2026-01-01', N'63104001'),
    (N'BT', N'FEE_AGENCIA', '2026-01-01', N'63109002'),
    (N'BT', N'FEE_AEREO',   '2026-01-01', N'63109002')
) AS source (sistema, concepto, vigente_desde, cuenta)
ON target.sistema = source.sistema AND target.concepto = source.concepto AND target.vigente_desde = source.vigente_desde
WHEN NOT MATCHED THEN
    INSERT (sistema, concepto, vigente_desde, vigente_hasta, cuenta, modificado_por)
    VALUES (source.sistema, source.concepto, source.vigente_desde, NULL, source.cuenta, N'semilla');

-- Centros de los casos de aceptación (sección 9)
DECLARE @comp_id INT = (SELECT compania_id FROM mc.companias WHERE libro = N'ACU' AND codigo = N'041');

IF NOT EXISTS (SELECT 1 FROM mc.centro_codigos WHERE sistema = N'ARCS' AND codigo = N'426006')
    EXEC mc.usp_crear_centro N'Direct Service (PPS)', '2026-01-01', N'426006', N'AV540', NULL, N'BICG', @comp_id, N'998', NULL, N'000-0000-000', N'semilla';

IF NOT EXISTS (SELECT 1 FROM mc.centro_codigos WHERE sistema = N'ARCS' AND codigo = N'411002')
    EXEC mc.usp_crear_centro N'Care Center', '2026-01-01', N'411002', N'AV510', NULL, N'BICG', @comp_id, N'998', NULL, N'000-0000-000', N'semilla';

IF NOT EXISTS (SELECT 1 FROM mc.centro_codigos WHERE sistema = N'ARCS' AND codigo = N'426014')
    EXEC mc.usp_crear_centro N'PPS Technical Support', '2026-01-01', N'426014', N'AV541', NULL, N'BICG', @comp_id, N'998', NULL, N'000-0000-000', N'semilla';

IF NOT EXISTS (SELECT 1 FROM mc.centro_codigos WHERE sistema = N'ARCS' AND codigo = N'411301')
    EXEC mc.usp_crear_centro N'PPS Sales', '2026-01-01', N'411301', N'AV310', NULL, N'BICG', @comp_id, N'161', NULL, N'000-0000-000', N'semilla';

IF NOT EXISTS (SELECT 1 FROM mc.centro_codigos WHERE sistema = N'ARCS' AND codigo = N'461101')
    EXEC mc.usp_crear_centro N'B2B Channel Mktg', '2026-01-01', N'461101', N'AV210', NULL, N'BICG', @comp_id, N'998', NULL, N'000-0000-000', N'semilla';

IF NOT EXISTS (SELECT 1 FROM mc.centro_codigos WHERE sistema = N'ARCS' AND codigo = N'490001')
    EXEC mc.usp_crear_centro N'Presidency', '2026-01-01', N'490001', N'AA010', NULL, N'ADM', @comp_id, N'999', N'ZZ', N'000-0000-000', N'semilla';
GO