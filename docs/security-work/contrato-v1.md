# SW-003 y SW-004 — Contrato propuesto v1

**Estado: aprobado por el usuario como diseño inicial; no implementado.** Referencias: [backlog](backlog.md) y [arquitectura](../security-library.md). El SDK proporciona señales declaradas por el cliente; no autentica sus propios resultados ni garantiza detectar toda instrumentación. Las decisiones todavía abiertas se mantienen en la sección de criterios de revisión.

## Alcance y capas

La app Flutter consume un plugin Dart; el plugin llama a la fachada Kotlin del AAR mediante un canal de plataforma. Una app Android nativa usa directamente esa fachada. Kotlin coordina checks Android y llama por JNI a `libadjoe_protection.so` y `libintegrity.so`. La política de autorización permanece en el servidor. El namespace elegido es `io.adjoe.protections` y el mínimo aprobado es Android 10 (API 29).

## Ciclo de vida y operaciones

| Operación | Entrada | Salida y comportamiento |
| --- | --- | --- |
| `initialize(config)` | Configuración versionada, checks habilitados y referencias disponibles | Inicializa una instancia y devuelve capacidades por check. Si el manifiesto es inválido, los checks afectados quedan en `ERROR` o `UNAVAILABLE`; no se presentan como exitosos. |
| `collectSignals(request)` | Motivo, checks y plazo | Devuelve un informe con un resultado por check solicitado. Solo recoge señales habilitadas y permitidas por plataforma. |
| `verifyIntegrity(request)` | Motivo, objetivos, checks y plazo | Devuelve resultados separados de función, segmento y referencias, identificando objetivo y manifiesto. |
| `close()` | Ninguna | Impide nuevas solicitudes y libera recursos cuando dejan de utilizarse; repetirla no produce error. |

Motivos iniciales: `STARTUP`, `RESUME`, `SENSITIVE_OPERATION`, `PERIODIC` y `MANUAL`. El SDK no autentica, no bloquea cuentas ni hace peticiones al backend automáticamente. El consumidor decide cuándo enviar resultados.

La fachada expone operaciones asíncronas. Cada instancia admite una comprobación activa; llamadas concurrentes reciben `BUSY` y el llamador decide reintentar. La app omite ticks periódicos ocupados; una operación sensible espera o reintenta y solicita una medición nueva. Las llamadas después de `close()` devuelven `CLOSED`. Configuración inválida se rechaza al inicializar; un check deshabilitado o no soportado se reporta como `UNAVAILABLE` con razón explícita.

El plazo limita la espera del llamador, no garantiza interrumpir una llamada nativa síncrona. Si vence, el resultado de ese check es `ERROR/TIMEOUT`; se descarta cualquier resultado tardío y la instancia permanece ocupada hasta que termine el trabajo. `close()` impide nuevas llamadas y solicita cancelación cooperativa; no libera memoria usada por trabajo aún activo. La implementación deberá documentar el límite operacional ante una llamada que nunca retorna.

## Datos y estados

Un informe tiene `schemaVersion`, `sdkVersion`, `requestId`, `reason`, `manifestId` cuando aplique y `checks`. `requestId` correlaciona, no demuestra autenticidad. Cada resultado incluye `checkId`, `status`, `reasonCode`, `source`, `ruleVersion`, `observability`, `observedAtMonotonicMs` y `durationMs`. Reloj monotónico se usa solo para medir edad dentro del mismo proceso; no es comparable entre reinicios ni verificable por el backend. El servidor registra su propia hora de recepción.

| Tipo | Estado | Significado |
| --- | --- | --- |
| Señal | `DETECTED` | Se observó el indicador definido por ese check. |
| Señal | `CLEAR` | El check terminó y no observó su indicador; no demuestra ausencia de amenazas. |
| Integridad | `MATCH` | Los valores observados coinciden con la referencia indicada. |
| Integridad | `MISMATCH` | Se observó una diferencia; no identifica su causa. |
| Ambos | `ERROR` | El check intentado falló o expiró; resultado indeterminado. |
| Ambos | `UNAVAILABLE` | No fue posible ejecutar el check por plataforma, configuración o capacidad ausente. |

`observability` es `COMPLETE` si se completó el alcance definido de esa regla, `PARTIAL` si solo se pudo evaluar parte, y `UNAVAILABLE` si no se observó. `COMPLETE` no implica cobertura completa del dispositivo. Una lectura parcial nunca debe dar `CLEAR` para todo el alcance; se conserva como `ERROR` o `UNAVAILABLE` y se pueden reportar hallazgos positivos parciales por separado.

Razones iniciales: `OBSERVED`, `NOT_OBSERVED`, `REFERENCE_DIFFERENT`, `REFERENCE_MISSING`, `REFERENCE_INCOMPATIBLE`, `TARGET_NOT_LOADED`, `UNSUPPORTED_ABI`, `CHECK_DISABLED`, `PERMISSION_DENIED`, `READ_FAILED`, `TIMEOUT`, `INTERNAL_ERROR`. `TARGET_NOT_LOADED` y ABI no soportada son `UNAVAILABLE`; lectura incompleta es `ERROR`; una referencia incompatible es `ERROR` de configuración, no evidencia de ataque. Una llamada global puede fallar con `INVALID_ARGUMENT`, `NOT_INITIALIZED`, `BUSY` o `CLOSED` sin inventar resultados de checks.

## Contratos por capa

### Kotlin y Dart

```text
SecuritySdk.initialize(config) -> Future<InitResult>
SecuritySdk.collectSignals(request) -> Future<SignalReport>
SecuritySdk.verifyIntegrity(request) -> Future<IntegrityReport>
SecuritySdk.close() -> Future<void>
```

`Future` representa una operación asíncrona; en Kotlin usar `suspend` o equivalente. Dart y Kotlin comparten nombres lógicos y semántica; el canal transmite mensajes versionados y nunca punteros. El adaptador convierte estados/códigos desconocidos a un valor desconocido conservando el código recibido; la política del backend no los trata como `CLEAR`/`MATCH`. No registrar datos sensibles en excepciones o logs.

### C y JNI

La ABI pública se definirá con funciones `extern "C"`, enteros de ancho fijo y estructuras con `struct_size` y `abi_version`. Prototipos conceptuales:

```c
int32_t security_init(const security_config_v1 *config, security_handle **out);
int32_t security_check(security_handle *handle, const security_request_v1 *request,
                       security_report_v1 *out);
void security_close(security_handle *handle);
```

Los tipos son un diseño, no declaraciones listas para compilar. C debe validar tamaños y versiones antes de leer campos; el consumidor no debe interpretar el layout de Dart/Kotlin como struct nativo. `security_init` reserva el handle, `security_close` lo libera tras finalizar el trabajo activo. El informe usa buffers proporcionados por el llamador con capacidad y longitud requeridas; ante capacidad insuficiente devuelve un código específico sin escritura fuera de límites. JNI copia los datos antes de liberar buffers. Referencias y configuración se copian o mantienen bajo ownership explícito durante la vida del handle. La instancia se serializa desde Kotlin; no se permite cierre concurrente con lectura de buffers.

## Configuración y capacidades

Configurar `applicationId`, variante/flavor, versión de app, checks habilitados, `manifestId`, límites y objetivos permitidos. No incluir claves secretas. Identificar ABI en ejecución y contrastarla con manifiesto; no seleccionar por nombre de archivo solamente. Release y debug necesitan referencias separadas por artefacto y ABI. Las reglas y rutas predefinidas deben ser acotadas: el consumidor no puede indicar al SDK que lea memoria o archivos arbitrarios sin validación de alcance.

`InitResult` expone versión, ABI, checks disponibles y por qué otros no están disponibles. Soporte de Android/ABI se define por matriz real, no por el hecho de que el SDK compile. El pipeline debe comprobar el ELF finalmente empaquetado; un manifiesto local no es raíz de confianza.

## Catálogo y confianza en backend

El servidor mantiene reglas por `checkId` y `ruleVersion`: descripción, fuente, confianza cualitativa inicial, condiciones de observabilidad y falsos positivos conocidos. No aceptar una puntuación enviada por el cliente como decisión. La confianza expresa fuerza del hallazgo **para su afirmación concreta**, no probabilidad de ataque; no sumar como independientes función y segmento que cubren los mismos bytes. IP, VPN, root y puertos son contextos con falsos positivos; bloqueo permanente por una sola señal no forma parte de este contrato.

El servidor valida autenticación, autorización y desafío de un solo uso ligado a operación/sesión y expiración. El reporte sigue siendo modificable o fabricable por el cliente: TLS, hash, firma local o desafío no prueban que se ejecutaron checks frescos. Comenzar con observación, límites temporales proporcionados y ruta de soporte. Minimizar datos y definir retención antes del piloto.

## Evolución y criterios de revisión

- [ ] Cerrar `minSdk`, compatibilidad por ABI, flavor y detalles de la operación de pago piloto (SW-001/SW-002).
- [ ] Aprobar campos obligatorios, límites de tamaño, catálogo inicial y política de observabilidad por check.
- [ ] Aprobar semántica de concurrencia, timeout, cancelación y ownership antes de escribir JNI.
- [ ] Versionar cambios incompatibles; probar consumidores con versiones anterior y nueva de Dart/Kotlin/C.
- [ ] Validar en Flutter y Android nativo: inicialización, estados, errores, cierre y comprobaciones autorizadas por variante/ABI.

Estas casillas son criterios futuros; no se han implementado ni probado en este documento.
