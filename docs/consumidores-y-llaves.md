# Consumidores de la API y sus llaves

La API de Maestros Contables (`/v1`) no usa contraseñas ni API keys compartidas. Cada sistema que
la consume (un **consumidor**) tiene un par de llaves **Ed25519**:

- **La privada** la guarda solo el consumidor. Con ella firma un token (JWT) en cada petición.
- **La pública** se registra aquí, en `CONSUMIDORES`. Con ella maestros comprueba la firma.

Maestros nunca guarda ni necesita la privada. Si alguien lee el `.env` de maestros, no puede hacerse
pasar por ningún consumidor.

Business Trip (BT) es un consumidor más. Su lado se explica en
`business-trip/docs/conexion-maestros.md`.

## 1. Formato de `CONSUMIDORES`

```
CONSUMIDORES=nombre:alcances:llave_publica,otro:alcances:llave_publica
```

| Campo | Valores |
|---|---|
| `nombre` | Minúsculas, números, `.`, `_` y `-` (máx. 50). Una sola entrada por nombre. Es el `iss` del token. |
| `alcances` | `lectura`, `escritura` o `lectura+escritura` |
| `llave_publica` | 32 bytes en base64url (la imprime el generador) |

Los consumidores se separan con coma, sin espacios. Si cambias `CONSUMIDORES`, la api tiene que
reiniciarse para tomar el cambio:

```bash
docker compose up -d --no-deps --force-recreate api
```

`--no-deps` evita que corra `db-init`.

## 2. Dar de alta un consumidor nuevo (por ejemplo, un ERP)

1. Genera su par de llaves. Guárdalo en un archivo, no en pantalla.

   Linux:
   ```bash
   docker compose exec -T api python -m app.core.llaves erp lectura > llaves-erp.txt
   chmod 600 llaves-erp.txt
   ```

   PowerShell. No uses `>`: escribe UTF-16.
   ```powershell
   docker compose exec -T api python -m app.core.llaves erp lectura | Set-Content -Encoding ascii llaves-erp.txt
   ```

   Da solo los alcances que el consumidor necesita: `lectura` es el valor por omisión y basta para
   consultar.

2. El archivo trae dos líneas:
   ```
   LLAVE_PRIVADA=…                          ← para el equipo del consumidor
   # En el .env de maestros, CONSUMIDORES: erp:lectura:<pública>
   ```

3. Agrega `erp:lectura:<pública>` a `CONSUMIDORES` en el `.env` de maestros, separado con coma, y
   reinicia la api (sección 1).

4. Entrega `LLAVE_PRIVADA` al responsable del consumidor por un canal seguro: en persona, en un
   gestor de secretos, o en un archivo cifrado que se abre con una contraseña dicha por teléfono.
   Nunca por correo ni por chat.

5. **Borra** `llaves-erp.txt`. Maestros no debe quedarse con ninguna privada.

## 3. Cambiar (rotar) la llave de un consumidor

Rota la llave cuando se sospeche que se filtró, cuando salga alguien que la tuvo o una vez al año.

- **Consumidor externo:** repite la sección 2 con el mismo nombre. Luego **reemplaza** su entrada en
  `CONSUMIDORES`; no agregues una segunda, porque el nombre debe ser único. Coordina el momento con el
  consumidor: en cuanto reinicias la api, su llave anterior deja de servir.
- **Business Trip:** BT genera su propia llave (`python -m app.core.maestros_llaves`) y solo pasa la
  pública. Sigue `business-trip/docs/conexion-maestros.md`, sección 3. Aquí solo se reemplaza la
  entrada `bt:…` y se reinicia la api **antes** que BT.

## 4. Quitar un consumidor

Borra su entrada de `CONSUMIDORES` y reinicia la api. Sus peticiones responden 401 de inmediato.

## 5. Para quien programa un consumidor

Cada petición lleva `Authorization: Bearer <token>`. El token es un JWT firmado con **EdDSA
(Ed25519)** y estos datos:

| Claim | Valor |
|---|---|
| `iss` | El nombre registrado en `CONSUMIDORES` |
| `aud` | `maestros-contables` |
| `iat`, `exp` | Vida máxima de 300 s (se tolera un desfase de reloj de 30 s). BT usa 60 s. |
| `jti` | Un valor único por token |
| `scope` (opcional) | Alcances pedidos, separados por espacio (`maestros.lectura maestros.escritura`). Solo puede reducir lo permitido, nunca ampliarlo. |
| `usr` (opcional) | Quién hizo el cambio dentro del consumidor (por ejemplo, el número de empleado). Queda en la bitácora. |

Referencia de implementación: `business-trip/api/app/core/maestros_api.py`.

## 6. Reglas

- Una llave por consumidor. Nunca compartas la misma entre dos sistemas.
- Las privadas no van a git, ni a correos, ni a chats, ni a tickets.
- El `.env` de maestros va con permisos 600. Respáldalo antes de editar `CONSUMIDORES`.
- Si la api rechaza a un consumidor (401), revisa en este orden:
  1. que el nombre del token sea igual al de `CONSUMIDORES`;
  2. que la pública registrada corresponda a su privada;
  3. que la api se haya reiniciado después del cambio;
  4. que el reloj del servidor del consumidor esté en hora.

  Para ver el motivo: `docker compose logs api --since 10m`.
