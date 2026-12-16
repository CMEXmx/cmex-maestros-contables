SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

-- Canales extraídos de Estructura IPSD_Centros de costos Agosto 2026
MERGE mc.canales AS target
USING (VALUES
    (N'000', N'ADM'),
    (N'101', N'EBSS'),
    (N'141', N'Retail'),
    (N'142', N'Photoshop'),
    (N'143', N'BCTV'),
    (N'155', N'North Zone BICG'),
    (N'161', N'PPS Sales'),
    (N'171', N'North Zone ITCG'),
    (N'172', N'E-commerce'),
    (N'173', N'New Business'),
    (N'208', N'Dealer'),
    (N'210', N'Wholesaler'),
    (N'232', N'Photo Service'),
    (N'244', N'ADM'),
    (N'996', N'ADMIN ITCG'),
    (N'998', N'ADMIN BICG'),
    (N'999', N'ADMIN')
) AS source (canal, nombre)
ON target.canal = source.canal
WHEN NOT MATCHED THEN
    INSERT (canal, nombre, activo, modificado_por) VALUES (source.canal, source.nombre, 1, N'migracion_2026');
GO