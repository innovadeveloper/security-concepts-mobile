# Biblioteca de seguridad `adjoe` — documentación de trabajo

SDK Android (`io.adjoe.protections`) con plugin Flutter para proteger apps propias: pinning TLS nativo con política remota firmada, verificación de integridad en memoria (función, segmentos, GOT) y señales de entorno (root, Frida, trazador, emulador, VPN/proxy). Estado: **prototipo de laboratorio**; nada está listo para producción.

## Documentos

| # | Documento | Contenido |
|---|---|---|
| — | [backlog.md](backlog.md) | Estado de cada ítem SW-xxx. Punto de partida. |
| 01 | [Alcance y piloto](01-alcance-y-piloto.md) | Objetivo, decisiones (namespace, API 29, ABIs), piloto de pagos QR, política inicial, estructura del SDK. |
| 02 | [Contrato y reglas](02-contrato-y-reglas.md) | Operaciones, estados, códigos implementados, catálogo de reglas con evasiones observadas, reglas del backend. |
| 03 | [Pinning y política remota](03-pinning-y-politica-remota.md) | Manifiesto de build, política firmada, rotación, gate de arranque (`CLOSE_APP`/`NOTIFY_APP`). |
| 04 | [Integridad](04-integridad.md) | F06–F08, referencias ARM64/ARMv7, herramienta de alteración controlada. |
| 05 | [Pipeline y distribución](05-pipeline-y-distribucion.md) | Herramientas de `tools/build`, flujos de build y actualización, verificación de APK/AAB, prueba de Google Play. |
| 06 | [Guía de laboratorio](06-guia-laboratorio.md) | Preparar la Mac, `~/adjoe-lab`, construir, instalar por ABI, pruebas, endpoint, root/Frida, limpieza. |
| 07 | [Evidencias](07-evidencias.md) | Resultados por equipo y tema; estado actual del endpoint y de las claves. |
| 08 | [Siguiente sesión: evasiones](08-siguiente-sesion-evasiones.md) | Plan para validar y contrarrestar Frida parchado, DenyList, inyección temprana y falsificación. |
| 09 | [Capacidades y casos de uso](09-capacidades-y-casos-de-uso.md) | Qué cubre el SDK y cómo se aplica en escenarios reales. |
| 10 | [Guía de build e integración](10-guia-build-e-integracion.md) | Entorno, OpenSSL, manifiesto, build de dos pasadas, compatibilidad (`compat.versions.toml`), integración Android/Flutter, distribución. |
| 11 | [Plan de pruebas en dispositivo](11-plan-de-pruebas-dispositivo.md) | Procedimiento reproducible de los bloques A–D sobre un APK consumidor, con arnés, Frida/ptrace y alteración de integridad. |

## Resumen del estado (28/12/2026)

| Área | Estado |
|---|---|
| Integridad F06–F08 | ARM64 y ARMv7 funcionan; alteración/restauración detectada por separado en AVD y Samsung A05 físico. |
| Pinning y política remota | Funciona en ARM64 y ARMv7: firma, anti-retroceso, vencimiento, comprobación de pins antes de guardar, gate configurable ante falta de red. Falta recuperación ante política vencida. |
| Señales | Detecciones reales de root, Frida y trazador; **evadidas** por Magisk DenyList y Frida parchado. |
| Distribución | Maven local; Nexus, CI y Google Play pendientes. |
| Compatibilidad | Probado en Android 12, 13, 15 y 16; **Android 10 (mínimo) sin probar**. |
| Backend | Sin implementar (desafío, reporte, política de riesgo). |

## Código relacionado

- `packages/adjoe_security_android/` — SDK (Kotlin, JNI, C++).
- `packages/adjoe_protections/` — plugin Flutter y app de ejemplo.
- `tools/build/` — generadores, verificadores y orquestación del build.
- `tools/lab/` — herramientas de laboratorio (alteración, Frida, trazador, UI por ADB, endpoint).
- `docs/fundamentals/` y el resto de `docs/` — laboratorio original F01–F10 sobre `libtarget.so`.
