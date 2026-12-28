# Pruebas ARMv7 pendientes

La ejecución inicial en el Samsung A16 con la app instalada como `armeabi-v7a` devolvió `MATCH` en función, segmentos y GOT. Es una línea base, no una validación integral. El 28 de diciembre de 2026 no había dispositivos conectados por ADB.

## Evidencia disponible sin dispositivo

El APK release existente y las referencias retenidas de la misma compilación pasaron el cotejo de ARM64 y ARMv7 con `verify_adjoe_splits.py`. Un ZIP de laboratorio construido a partir de las dos bibliotecas ARMv7 del mismo APK pasó el caso de selección exclusiva ARMv7. Se rechazaron una referencia ARMv7 alterada, una selección duplicada y un APK con ARMv7 sin referencias ni autorización de cobertura parcial. No se comprobó la firma ni se ejecutó el código Android en estas pruebas.

## Sesión con Android

1. Conectar un dispositivo o emulador que admita procesos de 32 bits y verificarlo con `adb devices -l`. Registrar modelo, versión Android y ABI soportadas (`adb shell getprop ro.product.cpu.abilist32`). La ABI del procesador por sí sola no demuestra la ABI de la app.
2. Usar un APK de laboratorio construido con `--enable-armv7` y referencias correspondientes. Instalarlo explícitamente con `adb install --abi armeabi-v7a /ruta/app-release.apk`; si ya existe una instalación incompatible, resolverla sin borrar datos sin revisar antes. Comprobar `primaryCpuAbi` con `adb shell dumpsys package com.example.adjoe_protections_example`.
3. Abrir la app y registrar los tres resultados de integridad, variante, digest del APK y duración. Repetir tras reiniciar el proceso. Probar alteración y restauración controladas en un entorno de laboratorio autorizado y registrar por separado función, segmentos y GOT.
4. Ejecutar los escenarios TLS existentes en `packages/adjoe_protections/example/integration_test/native_tls_test.dart` con una CA, host, pin y endpoint de laboratorio configurados. Registrar aceptación, pin distinto, hostname y CA incorrectos, y la ABI efectiva del proceso. Es necesario preparar un build de prueba con el AAR y política adecuados; una prueba Flutter por defecto puede recompilar o instalar otra variante.
5. Repetir actualización firmada de políticas, fallos de red y reinicio según [pruebas-actualizacion-remota.md](pruebas-actualizacion-remota.md). Documentar resultados y límites por dispositivo y versión. Repetir en Android 10 y otros equipos disponibles antes de declarar compatibilidad.

## Sesión V510B (28 de diciembre de 2026)

**Equipo:** V510B (fabricante `alps`, MediaTek), Android 12 / API 31, build `user`, sin `su`. `abilist=armeabi-v7a,armeabi`, `abilist64` vacío: solo admite procesos de 32 bits. Wi-Fi con DNS operativo hacia `beex-mobile-security.abexa.pe`.

**Build `build-001`** (Mac distinta de la de sesiones anteriores): OpenSSL 3.5.10 compilado con el digest fijado; `build_adjoe_example.py --enable-armv7 --check-aab` pasó. AAR `a5c4bb9d…`, APK `2c34b86f…`, AAB `8c85bdf3…`, ELF ARMv7 objetivo `e8c45ee3…` (Thumb, función de 368 bytes, un segmento, dos `R_ARM_JUMP_SLOT`). Las referencias ARM64 y ARMv7 coincidieron con APK y AAB. Evidencia fuera del repositorio en `~/adjoe-lab/evidence/build-001/` de esa Mac.

**Clave de actualización nueva:** se generó un par Ed25519 de laboratorio en esa Mac porque la clave anterior no estaba disponible; la política compilada usa CA `CA AbexaCloud` y el pin de hoja `TkYT…` (comprobado con `s_client`), además del pin de respaldo ficticio. Los APK compilados con la clave anterior rechazan las políticas firmadas con la nueva. El endpoint quedó sirviendo `valid-v4.json` (SHA-256 `143893eb…`).

| Escenario | Resultado en V510B |
|---|---|
| Instalación `--abi armeabi-v7a` | `primaryCpuAbi=armeabi-v7a` |
| Arranque con política firmada por otra clave (v2 anterior del endpoint) | Volvió al launcher; `no_backup/` sin política guardada |
| Arranque con `valid-v2.json` firmada con la clave nueva | `ALLOWED/PINNING_VERIFIED`; sobre de 1960 bytes guardado con el mismo SHA-256 servido |
| Integridad release F06/F07/F08 | `MATCH/MATCH/MATCH` en tres ejecuciones (44, 36, 27 ms) |
| Reinicio de proceso sin borrar datos | Gate `ALLOWED`, integridad `MATCH` (45 ms), política guardada intacta |
| TLS nativo (`native_tls_test.dart`, debug, IP explícita) | Pin válido `MATCH` (81 ms); pins distintos `MISMATCH`; hostname y CA distintos `ERROR/TLS_OR_CERTIFICATE_ERROR`; CA compiladas `MATCH` |
| Señales (`sdk_test.dart`, debug) | Las ocho señales de entorno `CLEAR` con observabilidad completa; `ROOT_SU_PATH` sin rutas inaccesibles; `buildType=user` |
| Red Wi-Fi desactivada | Actualización `ERROR/NETWORK_ERROR` sin cambiar el archivo; gate en ejecución y en arranque en frío cerró la app (sin excepción) porque la verificación TLS en vivo falla; con red restaurada volvió a `ALLOWED` |
| Firma alterada, `older-v1`, `expired-v3`, respuesta sin firma | `SIGNATURE_INVALID`, `VERSION_ROLLBACK_OR_CONFLICT`, `POLICY_INVALID`, `SIGNATURE_INVALID`; v2 conservada; gate siguió `ALLOWED` con la política guardada |
| Reintento idéntico de v2 | `OK`, sin cambio de archivo |
| `wrong-pin-v3.json` firmada | Se aceptó y guardó la v3; arranque en frío volvió al launcher |
| Publicar `valid-v4.json` tras guardar la v3 errónea | **Sin recuperación**: la descarga usa los pins de la v3 guardada y la app siguió cerrándose; solo al borrar datos de la app de ejemplo se aceptó la v4 y el gate dio `ALLOWED` |

Integridad final con la v4: `MATCH` (38 ms).

**Hallazgos:**

- Una política firmada válida con pins incorrectos bloqueaba la app de forma permanente hasta borrar datos o reinstalar. **Mitigado:** antes de guardar una versión más nueva, `storeDownloadedUpdate` hace un handshake con el alias de actualización usando la CA y los pins recibidos; si falla por pin/CA/TLS devuelve `POLICY_PINS_UNVERIFIED` sin guardar (por red, `NETWORK_ERROR`). Un reintento de la misma versión no repite el handshake. Con `build-003` en el V510B: `wrong-pin-v5.json` dio `POLICY_PINS_UNVERIFIED`, la v4 se conservó y el arranque en frío siguió `ALLOWED`; luego `valid-v5.json` dio `OK`, se guardó (`a57a51d0…`) e integridad `MATCH` (38 ms). Solo se comprueba el alias de actualización: un pin erróneo en otro alias afecta ese canal, pero se corrige con una versión posterior.
- El gate cierra la app sin conectividad aunque exista una política válida guardada. **Resuelto como opción de compilación:** `startupGate.onNetworkError` en el manifiesto (`CLOSE_APP` por defecto, `NOTIFY_APP`). Con `build-002` (`NOTIFY_APP`) en el V510B: con red `ALLOWED`; sin Wi-Fi, arranque en frío sin cerrar, con `BLOCKED/NETWORK_ERROR/action: NOTIFY_APP` y aviso propio del ejemplo; al restaurar la red, **Reintentar** dio `ALLOWED` e integridad `MATCH` (36 ms). Con la v3 de pins erróneos sembrada en `no_backup/`, la app se cerró igualmente (`PIN_MISMATCH` no es delegable). Con `build-003` (manifiesto sin `startupGate`, por defecto `CLOSE_APP`): con red `ALLOWED/CONTINUE`; sin Wi-Fi el arranque en frío volvió al launcher; con red restaurada, `ALLOWED`.
- `sdk_test.dart` esperaba `INTEGRITY_REFERENCE_NOT_CONFIGURED`; el AAR con referencias devuelve `ALL_REFERENCES_MATCH` en el APK debug, porque el ELF empaquetado es el mismo. Se ajustó la aserción.

**Pendiente:** alteración y restauración en ARMv7 (el V510B no tiene root; requiere otro equipo o Frida Gadget en APK de laboratorio), Android 10, más equipos ARMv7, DNS sin IP explícita en el test TLS, y verificación de entrega de Play/bundletool para ARMv7.

Los scripts de verificación de entrega de AAB y perfiles todavía requieren adaptación y ensayos ARMv7. El cotejo estático de un digest dentro del verificador no demuestra que todas las referencias se hayan incorporado correctamente ni sustituye la ejecución.

## Sesión Samsung A05 con root (28 de diciembre de 2026)

**Equipo:** Samsung SM-A055M, Android 15 / API 35, build `user`, `verifiedbootstate=green`, `abilist=arm64-v8a,armeabi-v7a,armeabi`. Magisk 28.1 (DenyList no aplicada), módulos Zygisk Next, HMA, PlayIntegrityFix, TrickyStore y trust-user-certs. frida-server 17.31.1 y `hluda-server` 16.1.11 (Frida parchado) presentes, detenidos al inicio y al final. APK `build-003`.

**VPN:** con WireGuard activo (`tun0`, propietario `com.wireguard.android`), la app no alcanzaba `443` del endpoint y el gate cerró la app por `NETWORK_ERROR` (5,3 s, tiempo de conexión). Se detuvo WireGuard para el resto de pruebas; queda detenido.

**Alteración y restauración** con `tools/lab/adjoe_integrity_device_tamper.py` (bytes de código escritos como root por `/proc/<pid>/mem`; la GOT por `mprotect` de su página RELRO). Un primer intento con `mprotect` sobre páginas de código dejó la página en `rw-` porque SELinux (execmod) impide volver a `r-x` una página modificada; se reinició la app y se cambió el método.

| ABI | Alteración | F06 | F07 | F08 | Tras restaurar |
|---|---|---|---|---|---|
| ARMv7 | Byte de `security_check_tracer_pid` | MISMATCH | MISMATCH | MATCH | 3 × MATCH, página `r-x` |
| ARMv7 | Byte de relleno de `e_ident` (fuera de F06) | MATCH | MISMATCH | MATCH | 3 × MATCH, página `r-x` |
| ARMv7 | Slot GOT `clock_gettime` → `open` | MATCH | MATCH | MISMATCH | 3 × MATCH, página `r--` |
| ARM64 | Las mismas tres | igual que ARMv7 | | | 3 × MATCH |

Las alteraciones ARM64 se hicieron mediante hluda: aunque evade los marcadores, F06–F08 detectaron el efecto. El código restaurado volvió a ejecutarse (`TRACER_PID`) sin fallos.

| Señal | Escenario | Resultado |
|---|---|---|
| `ROOT_SU_PATH` | Magisk sin DenyList | `DETECTED`, 1 de 4 rutas (`/system/bin/su` → `magisk`) |
| `ROOT_SU_PATH` | DenyList aplicada a la app (temporal, revertida) | `CLEAR`: Magisk oculta `su` y sus montajes |
| `FRIDA_MODULE_MARKERS` | frida-server 17.31.1 conectado / desconectado | `DETECTED` (1 ruta) / `CLEAR` |
| `FRIDA_MODULE_MARKERS` | hluda 16.1.11 conectado | `CLEAR`: evadido. Rastros observados: regiones anónimas `rwxp`/`r-xp`, `memfd:jit-cache` privado ejecutable y cinco hilos con nombres aleatorios |
| `TRACER_PID` | Trazador `ptrace` real (`tools/lab/ptrace_tracer.c`) / tras desconectar | `DETECTED/TRACER_PRESENT` / `CLEAR`; Frida no deja trazador |
| `ANDROID_DEBUG_BUILD`, `EMULATOR_BUILD_MARKERS` | Equipo físico | `CLEAR` |

**Pendientes:** señales que cubran Frida parchado (mapeos anónimos ejecutables, hilos, `memfd`), ocultamiento de root más allá de rutas `su`, inyección temprana (spawn/Zygisk), Android 10 y más equipos.
