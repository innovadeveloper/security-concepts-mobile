# 01 — Alcance, decisiones y piloto

Reúne inventario (SW-001), nombre y compatibilidad (SW-002), política inicial del piloto (SW-005), flujo de pagos y estructura distribuible (fase 1). Estado de cada ítem en el [backlog](backlog.md).

## Objetivo

SDK Android reutilizable con biblioteca de señales `libadjoe_protection.so`, verificador `libadjoe_integrity.so`, fachada Kotlin y adaptador Flutter. Expone resultados por señal para que las APIs sensibles apliquen políticas de riesgo en servidor. La v1 no integra Play Integrity ni modifica WSO2; el login previsto usa Authorization Code + PKCE por separado.

## Inventario y decisiones (SW-001, SW-002)

| Tema | Decisión o dato | Pendiente |
|---|---|---|
| Apps consumidoras | App de pagos QR (API REST HTTPS tokenizada + eventos MQTT) y apps de ubicación de buses (WebSocket/socket/MQTT) con consulta de movimientos por HTTPS. Amenazas: MITM e instrumentación con Frida. | Cliente y protocolo exactos por canal (HTTPS, WSS, MQTT/TLS), ACL del broker. |
| Piloto | BeexAPP Flutter + BeexPaymentWebApi (Java/Spring Boot, mantenida por el propietario). MposApp es externa y no integra el SDK. | Variante de producción, transporte MQTT/TLS. |
| Distribución | Google Play; flavor conocido `desarrollo_oficina`. | Flavor/variante de producción. |
| Nombre | `adjoe` interno; namespace Kotlin `io.adjoe.protections` (elegido por el usuario). Se parece a un tercero: no garantiza ausencia de colisiones. | Revisión de colisiones antes de distribuir fuera. |
| Android mínimo | Android 7.0 / API 24, configurable en `compat.versions.toml` (antes API 29). | API 24 probado solo en emulador ARM64. **Nunca probado en Android 10.** Política de versiones y matriz. |
| ABIs | `armeabi-v7a` y `arm64-v8a`. | Ver evidencias por ABI en [07](07-evidencias.md). |
| iOS | Fuera de alcance; un iPhone requiere SDK propio. | Confirmar si se desea. |
| Backend de ubicación | Ya tiene usuarios maliciosos: priorizar autenticación/autorización en servidor además de TLS. | Diseño backend (fase 5). |

## Estructura distribuible (fase 1)

```text
BeexAPP ──► plugin Flutter ──► AAR Android ──► JNI ──► libadjoe_protection.so / libadjoe_integrity.so
App Android nativa ──────────► AAR Android ──► JNI ──► (mismas bibliotecas)
```

- `packages/adjoe_security_android`: fachada `SecuritySdk`, JNI y C++; genera el AAR `io.adjoe.protections:security-android:0.1.0` sin dependencias de Flutter.
- `packages/adjoe_protections`: plugin Flutter que consume el AAR desde Maven local; ejemplo en `example/`.
- `packages/adjoe_security_android/native-example`: consumidor Android nativo mínimo.
- Checks sin implementar devuelven `UNAVAILABLE`, nunca `CLEAR`/`MATCH` ficticio. El `applicationId` de cada app es independiente del namespace del SDK.
- Distribución prevista en Nexus; hoy solo Maven local.

## Piloto: flujo de venta QR

| Momento | Control propuesto | Responsable |
|---|---|---|
| Arranque / reanudación | Gate de pinning y señales/integridad asíncronas. | SDK en BeexAPP; resultados no atestados. |
| Antes de crear venta | Checks frescos + reporte con desafío de un solo uso ligado a usuario y operación. | BeexAPP y API; el reporte puede falsificarse. |
| Creación y reintento | Vincular usuario, QR, importe y clave de idempotencia; estados permitidos. | API y persistencia. |
| Mensaje MQTT | TLS con validación de certificado y hostname; credenciales individuales y ACL por tópico. | Broker y clientes (pendiente de inventario). |
| Evento recibido | Tratarlo como notificación y confirmar estado por API autenticada. | BeexAPP y API. |
| Confirmación externa | Autenticación, autorización, estado, saldo y duplicados en servidor. Una señal de BeexAPP no acredita a MposApp. | API. |

```plantuml
@startuml
actor Usuario
participant BeexAPP as App
participant "SDK local" as SDK
participant BeexPaymentWebApi as API
participant "BD / estado" as DB
participant MQTT
participant MposApp as POS
Usuario -> App: Escanear QR
App -> API: Solicitar desafío autenticado
API --> App: Desafío de un solo uso
App -> SDK: Verificación fresca
SDK --> App: Señales e integridad
App -> API: Crear venta + desafío + reporte + idempotencia
API -> API: Autorizar y evaluar riesgo (reporte no confiable)
API -> DB: Validar reglas y crear venta
API -> MQTT: Publicar evento de venta
MQTT -> App: Notificar cambio de estado
MQTT -> POS: Notificar cambio de estado
App -> API: Consultar estado autenticado
POS -> API: Confirmar venta autenticada
API -> DB: Validar saldo, transición e idempotencia; registrar
API -> MQTT: Publicar resultado
MQTT -> App: Notificar resultado
App -> API: Confirmar estado final autenticado
@enduml
```

La comprobación local no demuestra al servidor que no se haya omitido un hook; un desafío limita replay pero no garantiza ejecución del SDK. No asumir atomicidad entre Redis, las dos bases y MQTT.

Preguntas abiertas: librerías y transportes de BeexAPP (MQTT sobre TLS, puerto, autenticación de cliente); autenticación actual de confirmaciones externas y delimitación de tópicos; datos que definen una venta y operación irreversible; coordinación ante fallos parciales; flavors y versiones del primer piloto.

## Política inicial del piloto (SW-005)

Aprobada como política inicial; no implementada.

| Estado recibido | Interpretación | Acción inicial (observación) |
|---|---|---|
| `MATCH` / `CLEAR` | Sin diferencia o indicador dentro de la cobertura del check. | Registrar; continuar con controles normales. |
| `MISMATCH` / `DETECTED` | Indicador concreto, no prueba definitiva de ataque. | Registrar código y versión; investigar. |
| `ERROR` / `UNAVAILABLE` | Sin resultado válido. | Registrar; no convertir a éxito ni atribuir ataque. |
| Reporte ausente, inválido o tardío | Indeterminado. | Registrar; no bloquear exclusivamente por ello. |

- El servidor conserva autenticación, autorización, validación de QR, estado, saldo e idempotencia; un `MATCH` no autoriza una venta.
- Tras medir por versión, Android y modelo, el backend puede activar `ALLOW`, `STEP_UP` (solo si existe realmente), `DENY` o `RETRY` (con límite y sin duplicar ventas), con despliegue gradual y rollback.
- IP pública observada por infraestructura confiable es contexto, no identidad; rate limiting temporal considerando NAT y VPN; sin bloqueos permanentes por defecto.
- Registrar identificador de evento, hora del servidor, versiones, estados y resultado de política. No registrar tokens, contraseñas, QR, claves, direcciones de memoria ni inventarios de certificados.
- **Pendientes:** plazos de retención, responsables de acceso, canal de reclamo, umbrales y política de errores antes de producción. La app debe poder mostrar un identificador de evento al rechazar una operación.
