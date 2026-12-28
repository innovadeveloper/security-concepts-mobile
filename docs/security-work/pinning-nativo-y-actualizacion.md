# Pinning nativo y actualización de política

## Qué se incorpora al ELF

El archivo de entrada para cada build es [`beex-security-manifest.example.json`](../../tools/build/manifests/beex-security-manifest.example.json). Es un manifiesto de **build**: `generate_embedded_ca.py` lee las CA y los pins de cada dominio y genera un header C++ que se compila dentro de `libadjoe_protection.so`. También incorpora el alias/ruta GET de actualización y la clave pública Ed25519. La clave privada para firmar actualizaciones se queda en el servidor o entorno seguro de firma y nunca entra en el ELF.

Campos del manifiesto:

| Campo | Uso |
|---|---|
| `schemaVersion` | Versión del formato del manifiesto de build. |
| `domains[].alias` | Identificador estable usado por el SDK, por ejemplo `PAYMENTS_API`. |
| `domains[].host` | Host DNS exacto autorizado. No se aceptan comodines. |
| `domains[].caCertificates` | Rutas relativas a certificados CA PEM; se compilan en el `.so`. |
| `domains[].pins` | Dos o más pins SPKI SHA-256 de bootstrap. El ejemplo conserva el pin observado del laboratorio y un respaldo ficticio que debe reemplazarse antes de una distribución real. |
| `update.endpointAlias` | Alias de dominio con el que se descarga la política. Debe existir en `domains`. |
| `update.path` | Ruta HTTPS GET del sobre firmado. |
| `update.signingPublicKey` | PEM Ed25519 público usado para validar la firma de la política remota. |

Antes de generar el header, el pipeline debe colocar los certificados públicos y la clave pública en las rutas del manifiesto. El ejemplo no contiene la CA ni la clave pública y no compila tal como está. No almacenar aquí la clave privada de firma.

El header que se usó en las pruebas de esta máquina se generó desde `/private/tmp/adjoe-step1-manifest.json`, con la CA de laboratorio, una CA adicional temporal, el pin observado más el respaldo ficticio y la clave pública Ed25519 de laboratorio. Ese manifiesto y sus archivos en `/private/tmp` son configuración temporal local; el ejemplo del repositorio documenta el formato que debe reemplazarlos en CI.

Desde la raíz del repositorio:

```sh
python3 tools/build/generate_embedded_ca.py \
  tools/build/manifests/beex-security-manifest.example.json \
  --output /tmp/adjoe-generated/embedded_ca.h

packages/adjoe_protections/example/android/gradlew \
  -p packages/adjoe_security_android \
  -PadjoeOpenSslDir=/ruta/openssl-android \
  -PadjoeCaHeader=/tmp/adjoe-generated/embedded_ca.h \
  publishReleasePublicationToLocalSdkRepository
```

El `--output` es el header generado, no el manifiesto. Gradle debe compilar el AAR con ese header para que el ELF lo incluya. Hay que regenerar y recompilar por app, entorno y variante cuando cambien CA, pins de bootstrap, endpoint, alias o clave pública. Para producción, reemplazar el pin de respaldo de laboratorio por un pin SPKI real y controlado.

## Qué publica el servidor

El endpoint `/security/pins` devuelve un sobre JSON compacto (`schemaVersion`, `payloadBase64`, `signatureBase64`). `payloadBase64` contiene el manifiesto de política firmado. La política remota declara `version`, `notBefore`, `notAfter` y las entradas `domains` con `alias`, `host`, `caCertificatesPem` y `pins`.

El JSON remoto **no puede agregar aliases ni hosts**: el código nativo exige que el conjunto corresponda a los aliases y hosts incluidos en el ELF. Puede reemplazar CA y pins de esos dominios si la firma, vigencia, forma y versión son válidas. El SDK rechaza retrocesos de versión y una versión igual con contenido diferente. La clave privada Ed25519 firma el payload exacto; la clave pública compilada lo verifica. El archivo aceptado se escribe de forma atómica en el área `noBackupFilesDir` y se vuelve a validar al leerlo.

Para rotar el certificado del endpoint, primero debe existir solapamiento: el pin/CA que usa la app actual debe seguir permitiendo descargar el documento nuevo. Publicar solo un pin nuevo que la versión instalada aún no conoce puede cortar la ruta de actualización; en ese caso hace falta una versión de app que incorpore el pin/CA siguiente.

## Activación al arrancar

El ejemplo llama `enforceStartupPinning(alias: 'PAYMENTS_API')` desde `initState`, antes de mostrar las acciones de la pantalla. En una app consumidora, se llama desde el arranque antes de habilitar login, pagos o solicitudes sensibles.

```mermaid
sequenceDiagram
    autonumber
    participant App as Flutter app
    participant Bridge as Plugin Kotlin
    participant SDK as SecuritySdk
    participant Native as libadjoe_protection.so
    participant Store as noBackupFilesDir
    participant API as beex-mobile-security.abexa.pe

    App->>Bridge: enforceStartupPinning(PAYMENTS_API)
    Bridge->>SDK: ejecutar en worker
    SDK->>SDK: initialize si aún no está inicializado
    SDK->>Native: refreshRemotePolicy()
    Native->>Store: leer política firmada vigente si existe
    alt política válida guardada
        Store-->>Native: CA y pins actuales
    else primer arranque
        Native->>Native: usar CA/pins bootstrap compilados
    end
    Native->>API: HTTPS GET /security/pins con TLS, CA y SPKI pin
    API-->>Native: sobre JSON firmado
    Native->>Native: verificar Ed25519, esquema, aliases/hosts, vigencia y versión
    opt política válida y versión aceptable
        Native->>Store: guardar sobre firmado atómicamente
    end
    SDK->>Native: verifyStoredPolicyAlias(PAYMENTS_API)
    Native->>Store: recargar y validar firma/vigencia
    Store-->>Native: CA y pins vigentes
    Native->>API: handshake TLS y validación SPKI
    API-->>Native: handshake result
    Native-->>SDK: OK o motivo de fallo
    alt razón OK
        SDK-->>Bridge: ALLOWED / CONTINUE
        Bridge-->>App: mostrar app
    else cualquier resultado distinto de OK
        SDK-->>Bridge: BLOCKED / CLOSE_ACTIVITY
        Bridge-->>App: finishAffinity()
    end
```

La descarga y el almacenamiento ocurren en código nativo. Kotlin solo orquesta la llamada JNI y el plugin cierra la tarea Android si el chequeo final del alias no devuelve `OK`. `finishAffinity()` termina las Activities de la tarea; Android decide cuándo destruir el proceso. No se usa `System.exit()`.

Una actualización remota rechazada no bloquea automáticamente si ya existe una política guardada válida y el handshake del alias con esa política sigue dando `OK`. En cambio, sin política usable, con firma/vigencia inválida al cargarla, con CA/hostname/pin incorrectos o sin poder completar la verificación TLS final, el gate devuelve `BLOCKED` y el plugin cierra la tarea. Esta versión es fail-closed ante falta de red durante el chequeo final: el modo avión también impedirá el arranque. Si se desea tolerancia offline, debe definirse después una política de antigüedad y acciones explícitas.

## Llamada desde una app

La API del plugin se ocupa de inicializar el SDK, intentar refrescar la política, verificar en vivo el alias y cerrar la tarea ante fallo:

```dart
final gate = await AdjoeProtections().enforceStartupPinning(
  alias: 'PAYMENTS_API',
);
if (gate['status'] != 'ALLOWED') {
  // El plugin ya pidió cerrar la tarea Android. No iniciar operaciones sensibles.
  return;
}
// Continuar con la app.
```

El resultado incluye `update` y `verification` para diagnóstico. La app no debe exponer detalles sensibles del error en mensajes al usuario. Un proceso instrumentado puede falsificar la respuesta de Dart/Kotlin o impedir el cierre; el gate local no es una atestación remota ni vuelve imposible saltarse el control. El backend aún debe aplicar su propio desafío fresco antes de operaciones sensibles.

## Hora de la última verificación

La biblioteca conserva en memoria, por alias, `lastAttemptAtUtc`, `lastSuccessAtUtc`, `lastStatus` y `lastReasonCode`. Se consulta con `getLastPinningCheck('PAYMENTS_API')`; para las verificaciones manuales por host se consulta usando el hostname. El gate y `verifyStoredPolicyAlias` actualizan el registro del alias. Un intento fallido actualiza la hora/estado del intento, pero conserva la hora de la última verificación exitosa. Si todavía no hubo una comprobación, ambas horas son `null`. `close()` limpia estos registros y un reinicio del proceso los pierde.

```dart
final pinningTelemetry = await sdk.getLastPinningCheck('PAYMENTS_API');
// Campos: lastAttemptAtUtc, lastSuccessAtUtc, lastStatus y lastReasonCode.
```

Estas horas son telemetría complementaria, no una prueba de pinning ni una autorización. Vienen del reloj local y un proceso manipulado puede alterar el resultado. El backend puede recibirlas como contexto, pero debe registrar su propia hora de recepción y decidir con sus controles de sesión/desafío. No se guardan en fichero y no se usan para permitir o rechazar solicitudes sensibles.

## Estado y límites

- Implementado: manifiesto de build → header → ELF, GET nativo sobre TLS, firma Ed25519, validación de política, versión/tiempo, almacenamiento atómico y verificación por alias.
- Implementado ahora: gate Flutter de inicio; solo `verification.reasonCode == OK` permite continuar. Ante fallo el plugin llama `Activity.finishAffinity()`.
- Implementado ahora: `getLastPinningCheck(aliasOrHost)` expone horas y último resultado en memoria, sin persistencia ni uso como autorización.
- Probado en emulador ARM64: política válida y repetida; rechazo sin firma, firma alterada, versión anterior y política vencida; en estos rechazos la v2 guardada siguió válida. Para el gate, se sembró una política v3 firmada con pins deliberadamente distintos: la Activity terminó y quedó al frente el launcher. Después se limpió el almacenamiento de la app; con el endpoint v2 válido, `MainActivity` permaneció abierta y el sobre firmado quedó guardado.
- Pendiente: reinicio de proceso/red offline Android, ARMv7, dispositivos físicos, variantes release y mecanismo de recuperación offline. La protección de versión local no resiste borrado de datos o control total del dispositivo.
