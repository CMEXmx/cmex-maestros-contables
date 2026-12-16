SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

IF N'$(APP_DB_USER)' <> SYSTEM_USER
BEGIN
    IF SUSER_ID(N'$(APP_DB_USER)') IS NULL
    BEGIN
        DECLARE @sql_login NVARCHAR(MAX) = N'CREATE LOGIN ' + QUOTENAME(N'$(APP_DB_USER)')
            + N' WITH PASSWORD = ' + QUOTENAME(N'$(APP_DB_PASSWORD)', '''')
            + N', DEFAULT_DATABASE = ' + QUOTENAME(N'$(DB_NAME)')
            + N', CHECK_EXPIRATION = OFF, CHECK_POLICY = ON;';
        EXEC sp_executesql @sql_login;
    END

    IF DATABASE_PRINCIPAL_ID(N'$(APP_DB_USER)') IS NULL
    BEGIN
        DECLARE @sql_user NVARCHAR(MAX) = N'CREATE USER ' + QUOTENAME(N'$(APP_DB_USER)')
            + N' FOR LOGIN ' + QUOTENAME(N'$(APP_DB_USER)') + N';';
        EXEC sp_executesql @sql_user;
    END

    IF DATABASE_PRINCIPAL_ID(N'rol_maestros_api') IS NULL
        CREATE ROLE [rol_maestros_api];

    GRANT EXECUTE ON SCHEMA::[mc] TO [rol_maestros_api];
    GRANT SELECT ON SCHEMA::[mc] TO [rol_maestros_api];

    DENY INSERT, UPDATE, DELETE ON SCHEMA::[mc] TO [rol_maestros_api];
    DENY INSERT, UPDATE, DELETE, SELECT, EXECUTE ON SCHEMA::[carga] TO [rol_maestros_api];

    DECLARE @sql_role NVARCHAR(MAX) = N'ALTER ROLE [rol_maestros_api] ADD MEMBER ' + QUOTENAME(N'$(APP_DB_USER)') + N';';
    EXEC sp_executesql @sql_role;
END
GO
