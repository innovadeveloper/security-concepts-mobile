# 07 — Evidencias de laboratorio

Resultados de laboratorio, no certificación para producción. `CLEAR` y `MATCH` describen solo lo observado por cada check en ese instante.

## Estado actual del entorno (29/12/2026)

| Elemento | Estado |
|---|---|
| Endpoint `beex-mobile-security.abexa.pe/security/pins` | Sirve `valid-v5.json` (SHA-256 `a57a51d035db9d9950b5686fde8a0c70b8832b7e131ba16aa049f47b7f77d27b`), firmado con la clave Ed25519. Válido hasta el 11/01/2027 aprox.: **renovar antes** o el gate fallará por política vencida. |
| Clave Ed25519 de laboratorio | Privada en `~/Downloads/adjoe-lab/private/` de la Mac activa; pública `MCowBQYDK2VwAyEAXxS4CLlu/2ph2PPCYWkuRLZBQcAOmpj0g/4o7XkTUxo=`. Los APK compilados con la clave anterior (otra Mac) rechazan las políticas actuales. |
| Fixtures | `~/Downloads/adjoe-lab/fixtures/` (`valid-v2/v4/v5`, `older-v1`, `expired-v3`, `bad-signature`, `unsigned`, `wrong-pin-v3/v5`) con `SHA256SUMS`. |
| Builds | `build-001` (inicial), `build-002` (`NOTIFY_APP`), `build-003` (`CLOSE_APP` + comprobación previa), `build-004` (`WRITABLE_EXEC_MAPPINGS` + `PRIVATE_EXEC_MEMFD` + `NOTIFY_APP`) en `~/Downloads/adjoe-lab/evidence/`. |
| V510B | `build-003` ARMv7 con v5 guardada. |
| Samsung A05 R92X627Z55Z | `build-004` instalado ARM64. Policy v5 sembrada manualmente en `no_backup/`. **WireGuard debe estar detenido** durante las pruebas (con él activo el TLS nativo da `NETWORK_ERROR`). Frida detenido; DenyList revertida al estado inicial. |
| AVD | Al limpiar el proxy global de una prueba se borró también la lista de exclusión global sin registrar su valor anterior. |

## Matriz de equipos

| Equipo | Android | ABI app | Root | Builds y fechas |
|---|---|---|---|---|
| AVD `emulator-5554` | 13 (API 33) | ARM64 | Sí (userdebug) | Sesiones previas a 28/12 |
| Samsung A16 SM-A165M | 16 (API 36) | ARM64 y ARMv7 | No | Línea base y bundletool |
| V510B (POS alps/MediaTek) | 12 (API 31) | ARMv7 (solo 32 bits) | No (`user`) | 28/12: `build-001/002/003` |
| Samsung A05 SM-A055M R92X627Z55Z | 15 (API 35) | ARMv7 y ARM64 | Magisk 28.1 | 28/12: `build-003`; 29/12: `build-004` |
| Android 10 | — | — | — | **Sin probar** |

## Integridad F06–F08

| Equipo / ABI | Línea base | Alteración función | Alteración segmento | Alteración GOT | Restauración |
|---|---|---|---|---|---|
| AVD ARM64 debug | `MATCH` (11 ms); release `MATCH` (23 ms) | F06+F07 `MISMATCH` | F07 `MISMATCH` | F08 `MISMATCH` | 3 × `MATCH`, permisos originales |
| A16 ARM64 (splits bundletool) | `MATCH` (21 ms) | — | — | — | — |
| A16 ARMv7 | `MATCH` (28 ms) | — | — | — | — |
| V510B ARMv7 release | `MATCH` 3/3 (27–45 ms), también tras reiniciar el proceso | — (sin root) | — | — | — |
| A05 ARMv7 release | `MATCH` (33 ms) | F06+F07 `MISMATCH` | F07 `MISMATCH` | F08 `MISMATCH` | 3 × `MATCH`, `r-x`/`r--` conservados |
| A05 ARM64 release | `MATCH` (40 ms) | F06+F07 `MISMATCH` | F07 `MISMATCH` | F08 `MISMATCH` | 3 × `MATCH` |
| A05 ARM64 `build-004` + frida-server 17 attach | `MATCH` sin Frida | `MISMATCH` (`EXECUTABLE_SEGMENTS`) con Frida attach | — | — | — |
| A05 ARM64 `build-004` + frida hooks `integrity_compare_sha256` → 0 | `MATCH` (UI muestra ALL_REFERENCES_MATCH; E5 confirmado) | — | — | — | — |

Las alteraciones del A05 ARM64 se hicieron a través de `hluda-server` (Frida parchado), que evade `FRIDA_MODULE_MARKERS`; F06–F08 detectaron igualmente el efecto. Método y problema de SELinux execmod en [04](04-integridad.md).

## Señales de entorno

| Señal | AVD ARM64 | V510B | A05 (root) |
|---|---|---|---|
| `ROOT_SU_PATH` | `UNAVAILABLE/PERMISSION_DENIED` (ruta inaccesible para la app; `su` existía para uid 0) | `CLEAR` completo | **`DETECTED`** (`/system/bin/su` → `magisk`); con DenyList aplicada a la app → **`CLEAR`** |
| `ANDROID_DEBUG_BUILD` | `DETECTED` (`userdebug`, contexto) | `CLEAR` (`user`) | `CLEAR` |
| `TRACER_PID` | `CLEAR`, también con Frida conectado | `CLEAR` | `CLEAR`; trazador `ptrace` real → **`DETECTED/TRACER_PRESENT`**, `CLEAR` al soltarlo |
| `FRIDA_MODULE_MARKERS` | Agente Frida: `DETECTED`, `CLEAR` tras retirarlo | `CLEAR` | frida-server 17.31.1: **`DETECTED`** (1 ruta), `CLEAR` al desconectar; hluda 16.1.11: **`CLEAR` (evadido)**; spawn mode: **`DETECTED`** (7 marcadores) |
| `WRITABLE_EXEC_MAPPINGS` *(nueva, build-004)* | — | `CLEAR` (0 regiones) | frida-server 17 attach: **`DETECTED`** (3 anon rwxp); hluda attach: **`DETECTED`** (3); spawn mode: **`DETECTED`** (5); limpio: **`CLEAR`** |
| `PRIVATE_EXEC_MEMFD` *(nueva, build-004)* | — | `CLEAR` (0 regiones) | frida-server 17 attach: **`DETECTED`** (3 /memfd privados exec); hluda attach: **`DETECTED`** (3); spawn mode: **`DETECTED`** (7); limpio: **`CLEAR`** |
| `EMULATOR_BUILD_MARKERS` | `DETECTED` (`SDK_MODEL`, `EMULATOR_HARDWARE`) | `CLEAR` | `CLEAR` |
| `ACTIVE_NETWORK_VPN` | WireGuard activo: `DETECTED/VPN_ACTIVE` | `CLEAR` | `CLEAR` (WireGuard detenido) |
| `ACTIVE_NETWORK_PROXY` / `DEFAULT_HTTP_PROXY` | Proxy global temporal: `DEFAULT_HTTP_PROXY` `DETECTED`, el otro `CLEAR`; ambos `CLEAR` sin proxy | `CLEAR` | `CLEAR` |
| `PACKAGE_IDENTITY` | Sin referencia: `UNAVAILABLE`; con referencia correcta `CLEAR`; paquete distinto `DETECTED` | igual (test) | `UNAVAILABLE` sin referencia |

Rastros de hluda observados en el A05 (candidatos a nuevas señales, ver [08](08-siguiente-sesion-evasiones.md)): regiones anónimas `rwxp` y `r-xp` nuevas, una región `/memfd:jit-cache` **privada y ejecutable** (la de ART es compartida `r--s`/`rw-s`), y 5 hilos nuevos con nombres aleatorios (`xqstYfaMATO`, `eXHLI`, `JxUzo`, `pool-ggbond`, uno con el nombre del proceso). `Process.enumerateModules()` del propio agente no listaba módulos de Frida.

## TLS nativo

| Equipo | Pin válido | Pin distinto | Hostname incorrecto | CA distinta | CA compiladas | Notas |
|---|---|---|---|---|---|---|
| AVD ARM64 | `MATCH` | `MISMATCH` | `ERROR` | `ERROR` | `MATCH` | IP explícita (DNS del AVD fallaba) |
| V510B ARMv7 | `MATCH` (81 ms) | `MISMATCH` | `ERROR` | `ERROR` | `MATCH` | IP explícita |
| A05 (build-004, sin VPN) | `MATCH` / `ALLOWED` (gate) | — | — | — | `MATCH` | WireGuard activo: `NETWORK_ERROR` en `verifyStoredAlias` (DNS/TCP nativo bloqueado). Sin VPN: gate `ALLOWED` en frío si policy pre-sembrada o tras descarga exitosa. |

## Política remota y gate

| Escenario | AVD ARM64 | V510B ARMv7 |
|---|---|---|
| Respuesta sin firma | `SIGNATURE_INVALID` | `SIGNATURE_INVALID`, v2 conservada |
| Política válida y reintento idéntico | `OK`, `OK` | `OK`, `OK` |
| Firma alterada | `SIGNATURE_INVALID`, v2 conservada | igual |
| Versión anterior | `VERSION_ROLLBACK_OR_CONFLICT`, v2 conservada | igual |
| Política vencida | `POLICY_INVALID`, v2 conservada | igual |
| Política firmada con otra clave | — | Gate cerró la app; nada guardado |
| Gate con pins incorrectos guardados | Cerró la tarea (launcher) | Cerró la tarea, también con `NOTIFY_APP` |
| Pins incorrectos en una versión nueva (antes de la comprobación previa) | — | Se guardaba y bloqueaba la app hasta borrar datos; una v4 válida posterior **no** la recuperaba |
| Pins incorrectos en una versión nueva (`build-003`) | — | `POLICY_PINS_UNVERIFIED`, v4 conservada, app `ALLOWED`; luego `valid-v5` `OK` |
| Reinicio de proceso | — (host) | `ALLOWED`, política intacta |
| Sin red, `CLOSE_APP` | — | `NETWORK_ERROR`, archivo intacto; app cerrada en ejecución y en frío |
| Sin red, `NOTIFY_APP` (`build-002`) | — | App abierta con aviso, `action: NOTIFY_APP`; **Reintentar** con red → `ALLOWED` |
| Concurrencia | 7 procesos en host: queda la versión mayor | — |

## Evasiones (resumen sesión 29/12/2026)

| # | Evasión | Resultado | Señales afectadas | Cobertura actual |
|---|---|---|---|---|
| E1 | Frida parchado `hluda-server` 17.31.1 | Evade `FRIDA_MODULE_MARKERS` | `FRIDA_MODULE_MARKERS` → `CLEAR` | **Cubierto**: `WRITABLE_EXEC_MAPPINGS` y `PRIVATE_EXEC_MEMFD` detectan hluda (3+3 en attach, 5+7 en spawn) |
| E2 | Magisk DenyList sobre la app | Root oculto | `ROOT_SU_PATH` → `CLEAR` (0/4 paths) | **Gap documentado**: DenyList oculta su paths. Señal útil como contexto; ausencia no es limpieza. Ver SW-208. |
| E3 | Frida no deja trazador ptrace | `TRACER_PID` no detecta Frida | `TRACER_PID` → `CLEAR` con Frida conectado | **Esperado y documentado**: señal cubre solo ptrace real, no Frida. |
| E4 | Spawn mode (inyección temprana) | Frida inyectado antes del primer check | Todas | **Detectado**: las 3 señales maps disparan en spawn (`frida_markers=7, rwxp=5, memfd=7`). Gate sigue pasando (Frida no afecta TLS nativo en attach). |
| E5 | Falsear resultados via JNI hook | `integrity_compare_sha256` → 0 forzado | `verifyIntegrity` completo | **Demostrado**: UI muestra `MATCH/ALL_REFERENCES_MATCH` con Frida activo. Confirma que resultados locales no son attestation; el backend necesita desafío propio (SW-501). |

## Builds y pipeline

- `build_adjoe_example.py --enable-armv7 --check-aab`: referencias ARM64 y ARMv7 coincidieron con APK y AAB en `build-001/002/003` (ELF ARMv7 `build-001` `e8c45ee3…`, `build-003` `948e0a90…`).
- bundletool 1.18.3: perfiles del A16 y del emulador ARM64 verificados; firmante incorrecto, split ausente o duplicado rechazados. ARMv7 no cubierto en conjuntos de entrega.
- Pruebas de host: `test_generate_embedded_ca`, `test_native_update_signature`, `test_update_http`, `test_update_policy` y `test_update_store` pasan tras los cambios del 28/12. `ModuleMarkerCheckTest` (11 casos, incluye 7 nuevos para `WRITABLE_EXEC_MAPPINGS` y `PRIVATE_EXEC_MEMFD`) pasa en `build-004`. `test_verify_debug_references` no se volvió a ejecutar.
- `build-004`: ARM64 + ARMv7, `kStartupNetworkErrorAction=1` (`NOTIFY_APP`), señales `WRITABLE_EXEC_MAPPINGS` + `PRIVATE_EXEC_MEMFD` incluidas, F06/F07/F08 verificados. APK en `~/Downloads/adjoe-lab/evidence/build-004/app-release.apk`.
- Google Play: no ejecutado.
