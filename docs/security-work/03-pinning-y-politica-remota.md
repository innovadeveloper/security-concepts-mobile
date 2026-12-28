# 03 — Pinning TLS y política remota firmada

Cubre SW-307, SW-308, SW-309 y la política de SW-602/603. Evidencias en [07](07-evidencias.md).

## Política TLS

- Ancla de confianza: CA privada (`CA AbexaCloud`) por dominio. Se valida cadena, vigencia, hostname (SAN) y después el pin SPKI SHA-256 de la hoja. Nunca trust-all ni verificador de hostname permisivo.
- Cada dominio: DNS exacto (sin comodines), 1–8 CA y **2–8 pins distintos** (activo + respaldo). Un dominio sin política produce error de configuración.
- El cliente TLS nativo (OpenSSL 3.5.10 dentro de `libadjoe_protection.so`) exige TLS ≥ 1.2, SNI y `SSL_set1_host`. Conexión y E/S con 5 s de plazo; `getaddrinfo` no tiene plazo garantizado.
- **El SDK no protege automáticamente otros stacks**: HTTPS de Dart, OkHttp, WebView, MQTT o WebSocket necesitan su propia integración (SW-601). El handshake nativo no protege conexiones posteriores.

## Manifiesto de build

Entrada por app/entorno/variante, por ejemplo [`beex-security-manifest.example.json`](../../tools/build/manifests/beex-security-manifest.example.json). `tools/build/generate_embedded_ca.py` lo valida y genera un header C++ que se compila dentro del ELF.

| Campo | Uso |
|---|---|
| `schemaVersion` | `1`. |
| `domains[].alias` | Identificador estable (`PAYMENTS_API`), `[A-Z][A-Z0-9_]{1,31}`. |
| `domains[].host` | Host DNS exacto en minúsculas. |
| `domains[].caCertificates` | Rutas relativas a PEM con `CA:TRUE`; se compilan en el `.so`. |
| `domains[].pins` | 2–8 pins `sha256/<base64 de 32 bytes>` de bootstrap. |
| `update.endpointAlias` | Alias del endpoint de política; debe existir en `domains`. |
| `update.path` | Ruta HTTPS GET del sobre firmado (`/security/pins`). |
| `update.signingPublicKey` | PEM público **Ed25519**. Una clave privada se rechaza. |
| `startupGate.onNetworkError` | Opcional. `CLOSE_APP` (por defecto) o `NOTIFY_APP`. Solo afecta `NETWORK_ERROR` del gate. **No viaja en la política remota.** |

```sh
python3 tools/build/generate_embedded_ca.py /ruta/manifiesto.json --output /ruta/embedded_policy.h
packages/adjoe_protections/example/android/gradlew -p packages/adjoe_security_android \
  -PadjoeOpenSslDir=/ruta/openssl-android -PadjoeCaHeader=/ruta/embedded_policy.h \
  publishReleasePublicationToLocalSdkRepository
```

`generate_embedded_ca.py` usa el `openssl` del `PATH`: en macOS debe ser OpenSSL 3, no LibreSSL. Regenerar y recompilar cuando cambien CA, pins de bootstrap, endpoint, alias, clave pública o `startupGate`. El pin de respaldo del ejemplo es ficticio: reemplazarlo antes de distribuir.

## Política remota

El endpoint devuelve un sobre JSON compacto `{schemaVersion, payloadBase64, signatureBase64}`. El payload declara `schemaVersion`, `version`, `notBefore`, `notAfter` y `domains[]` con `alias`, `host`, `caCertificatesPem`, `pins`.

Reglas aplicadas en nativo antes de guardar:

1. Descarga por TLS con la CA y pins de la **política guardada** (o los compilados si no hay ninguna).
2. HTTP 200, `Content-Length` único y exacto; sin redirecciones, compresión ni chunking; máximo 256 KiB.
3. Firma Ed25519 válida con la clave compilada; base64 canónico.
4. Esquema, versión positiva, vigencia según reloj del dispositivo, mismos aliases y hosts que el ELF (no puede agregar dominios), CA y pins válidos y sin duplicados.
5. Versión mayor que la guardada; misma versión solo si el contenido es idéntico (reintento idempotente).
6. **Comprobación previa al guardado:** si la versión es nueva, handshake con el host del alias de actualización usando la CA y pins **recibidos**. Si falla por pin/CA/TLS → `POLICY_PINS_UNVERIFIED`; por red → `NETWORK_ERROR`. En ambos casos no se guarda nada.
7. Escritura atómica (temporal + `fsync` + `renameat`, con `flock`) en `noBackupFilesDir/signed-policy.json`. Cada lectura vuelve a validar firma y vigencia.

Límites: la comprobación del paso 6 solo cubre el alias de actualización (un pin erróneo en otro alias se corrige con una versión posterior); la protección anti-retroceso no sobrevive a borrado de datos o reinstalación; el reloj y el almacenamiento local no son raíces de confianza en un dispositivo comprometido. Una política guardada vencida impide actualizar: **la recuperación ante vencimiento sigue sin definir.**

### Rotación

Cada política nueva debe incluir el pin del certificado que el servidor usa **ahora** más el siguiente; si no, la comprobación del paso 6 la rechaza. Orden: publicar política con pin actual + nuevo → esperar adopción → rotar el certificado del servidor → publicar política retirando el pin viejo. Rotar la CA exige el mismo solapamiento con ambas CA. Cambiar la clave pública de firma o ampliar hosts requiere un SDK/app nuevo.

### Firmar una política

```sh
python3 tools/build/create_signed_policy.py \
  --baseline /ruta/manifiesto-build.json --policy /ruta/manifiesto-actualizado.json \
  --private-key /ruta/segura/ed25519-private.pem \
  --version N --not-before UNIX_UTC --not-after UNIX_UTC \
  --output /ruta/salida/pins.json --openssl "$(which openssl)"
```

Exige aliases/hosts iguales al build, ventana vigente y que la clave privada corresponda a la pública compilada. No publica. Para fixtures fuera de vigencia usar `create_lab_pin_payload.py` + `sign_lab_update.py`. Publicar el archivo **byte a byte**; el endpoint de laboratorio es un nginx descrito en `tools/lab/pins-endpoint/`.

## Gate de arranque

`enforceStartupPinning(alias)` se llama antes de habilitar login, pagos o solicitudes sensibles.

```mermaid
sequenceDiagram
    autonumber
    participant App as App Flutter
    participant Plugin as Plugin Kotlin
    participant SDK as SecuritySdk
    participant Native as libadjoe_protection.so
    participant Store as noBackupFilesDir
    participant API as Endpoint de política

    App->>Plugin: enforceStartupPinning(alias)
    Plugin->>SDK: en hilo de trabajo
    SDK->>Native: refreshRemotePolicy()
    Native->>API: GET con CA/pins guardados o compilados
    API-->>Native: sobre firmado
    Native->>Native: firma, esquema, vigencia, versión
    opt versión nueva
        Native->>API: handshake con CA/pins recibidos
        Native->>Store: guardar solo si coincide
    end
    Note over SDK: un fallo de actualización no bloquea por sí solo
    SDK->>Native: verifyStoredPolicyAlias(alias)
    Native->>API: handshake TLS con la política vigente
    Native-->>SDK: OK o motivo
    alt OK
        SDK-->>App: ALLOWED / CONTINUE
    else NETWORK_ERROR y startupGate=NOTIFY_APP
        SDK-->>App: BLOCKED / NOTIFY_APP (la app muestra su aviso)
    else cualquier otro fallo
        SDK-->>Plugin: BLOCKED / CLOSE_ACTIVITY
        Plugin->>App: finishAffinity()
    end
```

- Solo `verification.reasonCode == OK` permite continuar. Pin, CA, hostname, política inválida o ausente **siempre** cierran.
- Con `NOTIFY_APP`, la app no debe iniciar operaciones protegidas; el ejemplo muestra "Sin conexión o error de red" con **Reintentar**.
- Una VPN que no enruta el endpoint produce `NETWORK_ERROR` (observado con WireGuard).
- `finishAffinity()` termina las Activities; Android decide cuándo destruir el proceso. No se usa `System.exit()`.
- Un proceso instrumentado puede falsificar la respuesta o impedir el cierre: el gate no es una atestación; el backend aplica su propio desafío.

```dart
final gate = await AdjoeProtections().enforceStartupPinning(alias: 'PAYMENTS_API');
if (gate['action'] == 'NOTIFY_APP') {
  // Mostrar aviso de red propio y permitir reintentar. No continuar.
} else if (gate['status'] != 'ALLOWED') {
  return; // El plugin ya pidió cerrar la tarea.
}
```

## Telemetría de la última verificación

`getLastPinningCheck(aliasOrHost)` devuelve `lastAttemptAtUtc`, `lastSuccessAtUtc`, `lastStatus` y `lastReasonCode` en memoria (se pierden al cerrar o reiniciar). Reloj local, manipulable: es contexto para el backend, no autorización.
