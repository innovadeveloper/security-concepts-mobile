# 02 — Contrato v1 y catálogo de reglas

Contrato (SW-003, SW-004) aprobado como diseño inicial; la implementación cubre parte de él. Catálogo (SW-206) es una propuesta para el backend, que aún no la almacena ni aplica.

## Capas

La app Flutter llama al plugin Dart; el plugin usa un canal de plataforma hacia la fachada Kotlin `SecuritySdk` del AAR. Una app nativa usa la fachada directamente. Kotlin coordina checks Android y llama por JNI a `libadjoe_protection.so` (señales, TLS, política) y `libadjoe_integrity.so` (F06–F08). La autorización permanece en el servidor.

## Operaciones

### Diseñadas

| Operación | Comportamiento |
|---|---|
| `initialize(config)` | Inicializa y devuelve capacidades por check; configuración inválida no produce éxitos. |
| `collectSignals(request)` | Un resultado por check solicitado. |
| `verifyIntegrity(request)` | Resultados separados de función, segmento y referencias. |
| `close()` | Impide nuevas solicitudes; repetirla no produce error. |

Motivos previstos: `STARTUP`, `RESUME`, `SENSITIVE_OPERATION`, `PERIODIC`, `MANUAL`. Una comprobación activa por instancia: llamadas concurrentes reciben `BUSY`; después de `close()`, `CLOSED`. El plazo limita la espera del llamador, no interrumpe una llamada nativa síncrona (`ERROR/TIMEOUT` y resultado tardío descartado).

### Implementadas hoy (plugin `AdjoeProtections`)

| Método | Notas |
|---|---|
| `initialize({expectedPackage, expectedSigners})` | Sin argumentos de motivo ni plazo todavía. |
| `collectSignals()` / `verifyIntegrity()` | Síncronas en Kotlin; el plugin las ejecuta en un hilo de trabajo. |
| `enforceStartupPinning(alias)` | Gate de arranque; ver [03](03-pinning-y-politica-remota.md). |
| `refreshRemotePolicy()` / `verifyStoredPolicyAlias(alias)` / `getLastPinningCheck(key)` | Política remota firmada y telemetría en memoria. |
| `verifyNativeTls` / `configureNativeTls` / `verifyConfiguredNativeTls` / `verifyEmbeddedNativeTls` | Pruebas de handshake nativo; laboratorio. |
| `close()` | Limpia políticas en memoria y telemetría. |

Pendiente del contrato: motivo, plazo, `requestId`, `observedAtMonotonicMs`, ABI C pública versionada (`security_init/check/close` con `struct_size` y `abi_version`).

## Estados

| Tipo | Estado | Significado |
|---|---|---|
| Señal | `DETECTED` | Se observó el indicador definido por ese check. |
| Señal | `CLEAR` | El check terminó sin observar su indicador; **no demuestra ausencia de amenazas**. |
| Integridad | `MATCH` / `MISMATCH` | Coincide o difiere de la referencia; `MISMATCH` no identifica la causa. |
| Ambos | `ERROR` | Intento fallido o expirado; indeterminado. |
| Ambos | `UNAVAILABLE` | No ejecutable por plataforma, configuración o capacidad ausente. |

`observability`: `COMPLETE` (alcance de la regla completado, no del dispositivo), `PARTIAL`, `UNAVAILABLE`. Una lectura parcial nunca produce `CLEAR` global.

### Códigos implementados

| Ámbito | `reasonCode` |
|---|---|
| Señales | `NOT_OBSERVED`, `ARTIFACT_PRESENT`, `MARKER_OBSERVED`, `TRACER_PRESENT`, `VPN_ACTIVE`, `PROXY_CONFIGURED`, `DEBUG_BUILD_TYPE`, `UNKNOWN_BUILD_TYPE`, `EMULATOR_MARKER`, `IDENTITY_DIFFERENT`, `EXPECTED_IDENTITY_NOT_CONFIGURED`, `SIGNERS_MISSING`, `SIGNING_INFO_MISSING`, `PERMISSION_DENIED`, `READ_FAILED`, `READ_LIMIT_EXCEEDED`, `INVALID_FORMAT`, `PROPERTY_UNAVAILABLE`, `NO_ACTIVE_NETWORK`, `NETWORK_CHANGED_OR_UNAVAILABLE`, `SERVICE_UNAVAILABLE`, `NATIVE_UNAVAILABLE` |
| Integridad | `REFERENCE_MATCH`, `ALL_REFERENCES_MATCH`, `REFERENCE_DIFFERENT`, `INTEGRITY_MISMATCH`, `INTEGRITY_CHECK_ERROR`, `INTEGRITY_REFERENCE_NOT_CONFIGURED`, `INTEGRITY_LIBRARY_UNAVAILABLE`, `TARGET_MODULE_UNAVAILABLE`, `REFERENCE_OR_MEMORY_UNAVAILABLE`, `GOT_SLOT_MISSING`, `GOT_SLOT_UNREADABLE`, `GOT_TARGET_MISMATCH`, `PROVIDER_MISMATCH*`, `PROVIDER_LOAD_FAILED`, `SYMBOL_RESOLUTION_FAILED` |
| TLS nativo | `PIN_MATCH`, `PIN_MISMATCH`, `NETWORK_ERROR`, `TLS_OR_CERTIFICATE_ERROR`, `INVALID_CONFIGURATION`, `NATIVE_TLS_UNAVAILABLE`, `EMBEDDED_CA_NOT_CONFIGURED` |
| Política remota | `OK`, `NETWORK_ERROR`, `TLS_OR_CERTIFICATE_ERROR`, `PIN_MISMATCH`, `UPDATE_NOT_CONFIGURED`, `ALIAS_NOT_FOUND`, `SIGNATURE_INVALID`, `POLICY_INVALID`, `STORAGE_ERROR`, `POLICY_NOT_STORED`, `VERSION_ROLLBACK_OR_CONFLICT`, `POLICY_PINS_UNVERIFIED` |
| Gate | `status` `ALLOWED`/`BLOCKED`, `reasonCode` `PINNING_VERIFIED` o el de la verificación, `action` `CONTINUE`/`CLOSE_ACTIVITY`/`NOTIFY_APP` |
| Errores globales | `INVALID_ARGUMENT`, `NOT_INITIALIZED`, `BUSY`, `CLOSED`, `INTERNAL_ERROR` |

Dart y Kotlin conservan códigos desconocidos; el backend nunca los trata como `CLEAR`/`MATCH`.

## Catálogo de reglas v1

Los niveles describen la fuerza de la observación para la afirmación escrita; no son probabilidades de fraude. La columna "Evasión observada" resume pruebas reales ([07](07-evidencias.md)).

| `checkId` | Afirmación | Confianza | Falsos positivos y límites | Evasión observada | Tratamiento inicial |
|---|---|---|---|---|---|
| `PACKAGE_IDENTITY` | Paquete o firmante distinto de la referencia configurada. | Media para discrepancia; baja para intención. | Variantes, claves debug, rotación de firma. | — | Revisar variante; no bloquear sola. |
| `ROOT_SU_PATH` | Artefacto `su` en una de 4 rutas consultadas. | Media si se observa; baja si no. | Permisos, rutas nuevas, software legítimo. | **Magisk DenyList → `CLEAR`.** | Correlacionar; ausencia no es limpieza. |
| `ANDROID_DEBUG_BUILD` | `Build.TYPE` de depuración. | Media para el build; baja como ataque. | Emuladores y QA; no prueba root. | — | Contexto de QA. |
| `TRACER_PID` | `TracerPid` ≠ 0 en `/proc/self/status`. | Media en ese instante. | Depuradores autorizados. | Frida inyecta y suelta `ptrace`: no deja trazador. | Señal temporal; correlacionar con integridad. |
| `FRIDA_MODULE_MARKERS` | Rutas en `/proc/self/maps` con marcadores configurados. | Media-alta para la coincidencia. | Nombres reutilizados. | **Frida parchado (hluda) → `CLEAR`.** Spawn mode: `DETECTED` (7). | Evidencia relevante; ausencia no es limpieza. Complementar con las dos señales siguientes. |
| `WRITABLE_EXEC_MAPPINGS` *(ruleVersion 1)* | Regiones `rwxp` anónimas (sin archivo) en `/proc/self/maps`. Proceso limpio tiene 0; inyectores crean al menos 3. | Alta para la anomalía W^X; media para atribuir herramienta. | JIT de ART no produce rwxp anónimo; confirmar en limpio por ABI. | **hluda attach: 3; frida-server attach: 3; spawn: 5. Limpio: 0.** | Correlacionar con `PRIVATE_EXEC_MEMFD`; no bloquear sola. |
| `PRIVATE_EXEC_MEMFD` *(ruleVersion 1)* | Mapeos `/memfd:*` privados (`p`) y ejecutables, excluyendo `jit-cache`. ART usa `/memfd:jit-cache` compartido (`r-xs`); Frida usa privado con nombre aleatorio. | Alta para la anomalía; media para herramienta. | Librerías futuras podrían usar memfd legítimamente; medir en limpio. | **hluda attach: 3 (`/memfd:hwkmt-gzytn-32.so`); frida-server: 3; spawn: 7. Limpio: 0.** | Correlacionar con `WRITABLE_EXEC_MAPPINGS`. |
| `EMULATOR_BUILD_MARKERS` | Propiedades `Build` de emulador. | Media para clasificar; baja para fraude. | Entornos virtuales legítimos, propiedades falsificadas. | — | Política por canal; no bloquear pagos sola. |
| `ACTIVE_NETWORK_VPN` | Red predeterminada con transporte VPN. | Alta para el transporte. | VPN legítima, split tunneling. | — | Contexto; nunca equivale a MITM. |
| `ACTIVE_NETWORK_PROXY` | Proxy HTTP en la red predeterminada. | Alta para la configuración. | Proxy institucional; transparente no visible. | — | Contexto de red. |
| `DEFAULT_HTTP_PROXY` | Proxy HTTP predeterminado expuesto a la app. | Alta para la configuración. | Correlaciona con el anterior: no sumar como independiente. | — | Contexto de red. |

Las verificaciones F06–F08 detectaron alteraciones hechas a través de Frida parchado, aunque la señal de marcadores no lo viera: tratarlas como señales complementarias.

`WRITABLE_EXEC_MAPPINGS` y `PRIVATE_EXEC_MEMFD` cubren el caso hluda (E1) y spawn mode (E4): ninguna de las dos depende del nombre del agente, por lo que el renombrado de hluda no las evade. DenyList de Magisk no afecta estas señales (Frida aún inyecta sus regiones). La falsificación de resultados (E5) es posible a nivel de cliente; el backend debe tratar todos los resultados como no confiables y usar desafío propio (SW-501).

### Reglas del evaluador del backend

1. Selección por `checkId` + `ruleVersion`; desconocida → `UNKNOWN_RULE`, no `CLEAR`.
2. El estado es dato no confiable; no aceptar del cliente confianza, puntuación ni decisión.
3. `ERROR`, `UNAVAILABLE`, `PARTIAL` o ausencia no se convierten en `CLEAR`.
4. `DETECTED` describe el indicador, no atribuye atacante; VPN, proxy, root y emulador son contexto.
5. No sumar como independientes señales que miden el mismo hecho (proxies; función y segmento que cubren los mismos bytes).
6. En el piloto, observación y métricas; `STEP_UP`/`DENY` requieren política separada, umbral medido y recuperación.

```json
{
  "catalogVersion": 1,
  "checkId": "ACTIVE_NETWORK_VPN",
  "ruleVersion": 1,
  "claim": "La red predeterminada visible para la app tiene transporte VPN",
  "confidence": "HIGH_FOR_TRANSPORT_OBSERVATION",
  "falsePositives": ["VPN corporativa", "VPN personal", "VPN de laboratorio"],
  "limitations": ["No identifica proveedor", "No demuestra MITM", "Split tunneling puede excluir la app"],
  "initialAction": "OBSERVE"
}
```

Pendiente para SW-206: persistencia versionada en Spring Boot, esquema final del reporte con el desafío de sesión, medición de falsos positivos por dispositivo y variante, pruebas del evaluador y retención.
