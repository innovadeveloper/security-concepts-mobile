# 08 — Siguiente sesión: validar y contrarrestar evasiones

Instrucciones para continuar desde la sesión del 28/12/2026. Leer antes [07](07-evidencias.md) (resultados) y [06](06-guia-laboratorio.md) (procedimiento). Todo se hace sobre la app de ejemplo `com.example.adjoe_protections_example` en equipos de laboratorio autorizados.

## Evasiones detectadas

| # | Evasión | Señal afectada | Resultado observado | Prioridad |
|---|---|---|---|---|
| E1 | Frida parchado (`hluda-server` 16.1.11) | `FRIDA_MODULE_MARKERS` | `CLEAR` con el agente inyectado. F06–F08 sí detectaron alteraciones hechas con él. | Alta |
| E2 | Magisk DenyList aplicada a la app | `ROOT_SU_PATH` | `CLEAR`; sin rastros de Magisk en `mountinfo` del proceso. | Media |
| E3 | Frida no deja trazador `ptrace` persistente | `TRACER_PID` | `CLEAR` con Frida conectado (esperado; la señal solo cubre `ptrace`). | Baja (documentar) |
| E4 | Inyección temprana (spawn, Gadget, módulo Zygisk) | Todas | **No probado.** Un hook antes del primer check puede falsear resultados. | Alta |
| E5 | Falsear el resultado en Kotlin/Dart o JNI | Todas | **No probado.** Esperado: posible; límite del diseño (resultados no atestados). | Media (documentar con evidencia) |

## Preparación

1. Samsung A05 `R9WW70LL5AX` conectado (root, ARMv7 + ARM64). Opcionales para falsos positivos: V510B `V510BCF071145423001` (sin root, 32 bits), AVD ARM64, A16.
2. En la Mac del laboratorio existe `~/adjoe-lab/` ([06 §2](06-guia-laboratorio.md)). Si no, reconstruirlo; si la clave Ed25519 no está, generar par nuevo, compilar y publicar fixtures nuevos.
3. **El endpoint sirve `valid-v5.json` válido hasta ~11/01/2027.** Si venció, firmar `valid-v6` vigente y pedir al propietario que la publique antes de abrir la app.
4. WireGuard del A05 debe estar detenido o excluir la app; con él activo el gate cierra por `NETWORK_ERROR`.
5. Cliente Frida 17.31.1 (sistema) para `frida-server`; `~/adjoe-lab/venv-frida16/bin/python` (16.1.11) para `hluda-server`. Las versiones mayores deben coincidir.
6. APK de partida: `~/adjoe-lab/evidence/build-003/app-release.apk` con sus referencias. Tras cambiar el SDK, crear `build-004`.

## E1 — Frida parchado

**Objetivo:** encontrar indicadores visibles para la app que distingan un proceso con agente parchado de uno limpio, con falsos positivos medidos.

1. Capturas en limpio (sin servidor Frida en ejecución), por ABI (`--abi armeabi-v7a` y `arm64-v8a`) y en al menos dos equipos sin root:
   ```sh
   tools/lab/process_snapshot.sh R9WW70LL5AX /tmp/a05-v7-limpio
   ```
   Repetir tras usar la app un minuto (Flutter/ART JIT crean regiones nuevas) para separar ruido normal.
2. Capturas con agente: iniciar `hluda-server`, conectar con `~/adjoe-lab/venv-frida16/bin/python tools/lab/frida_attach_signals.py` (o un script que mantenga la sesión) y capturar. Repetir con frida-server 17.31.1.
3. Comparar con `diff` los `.maps.txt` y `.threads.txt`. En la sesión anterior aparecieron: regiones anónimas `rwxp`, `r-xp`, `/memfd:jit-cache` privado ejecutable y 5 hilos con nombres aleatorios.
4. Candidatos de señal (decidir con datos; cada uno con `ruleVersion` nuevo y su catálogo):
   - `ANON_EXEC_MAPPINGS`: regiones ejecutables sin archivo respaldo, excluyendo las legítimas observadas en limpio (JIT de ART `[anon:dalvik-jit-code-cache]`, `memfd:jit-cache` compartido). Medir cuántas tiene un proceso limpio por equipo y ABI.
   - `PRIVATE_EXEC_MEMFD`: mapeos `memfd:` privados (`p`) con permiso de ejecución.
   - `WRITABLE_EXEC_MAPPINGS`: cualquier `rwxp` (W^X debería impedirlo en apps normales; confirmar en limpio).
   - Hilos: descartar si los nombres aleatorios no son distinguibles del ruido; medir antes.
   - Hooks inline en funciones de `libc` usadas por el SDK (comparar prólogos con el archivo en disco): evaluar como extensión de F06.
5. Implementar el candidato elegido en `libadjoe_protection.so` (C++, lectura acotada de `/proc/self/maps` como `FRIDA_MODULE_MARKERS`), exponerlo en `collectSignals()`, pruebas de host del analizador con mapas de ejemplo limpios y contaminados, `build-004`, y medir:
   - limpio en V510B, A05 (ambas ABI), AVD y A16 → debe ser `CLEAR`;
   - frida-server 17 y hluda 16 → `DETECTED`;
   - registrar falsos positivos y coste (ms).
6. Probar también `fsd` (frida-server renombrado en el A05) y modo spawn (ver E4).

## E2 — Root oculto con DenyList

1. Con la app en la DenyList (`magisk --denylist add PKG && magisk --denylist enable`), registrar qué ve la app: `ROOT_SU_PATH`, `/proc/self/mounts` y `mountinfo`, propiedades (`ro.boot.verifiedbootstate`, `ro.boot.flash.locked`, `ro.debuggable`, `ro.secure`), estado de SELinux, paquetes visibles (HMA puede ocultarlos) y mapeos con Zygisk.
2. Repetir sin DenyList para obtener la diferencia y con Zygisk Next/Shamiko si se instala.
3. Esperado: ocultar root es una carrera continua; documentar qué indicadores sobreviven y su tasa de falsos positivos. Proponer en el backlog evaluar Play Integrity o atestación de claves (fuera de v1) como señal de servidor.
4. **Revertir** la DenyList al estado inicial (estaba **no aplicada**, con Yape y Tarjeta Oh en la lista: no tocarlas).

## E3 — Trazador

1. Ampliar la prueba: `ptrace_tracer.c` se engancha solo al hilo principal. Probar engancharse a otro hilo (`/proc/PID/task/TID`) y verificar si `TRACER_PID`, que lee `/proc/self/status` del líder, lo ve.
2. Si no lo ve, evaluar leer `TracerPid` de cada `/proc/self/task/*/status` con límite de hilos.
3. Documentar que Frida no deja trazador: `TRACER_PID` no es una señal de Frida.

## E4 — Inyección temprana

1. Modo spawn: `frida -U -f com.example.adjoe_protections_example` (cliente adecuado) con un script que no altere nada; abrir la app y recoger señales e integridad. ¿`FRIDA_MODULE_MARKERS` lo detecta? ¿El gate pasa?
2. Spawn con un hook que haga devolver `MATCH`/`CLEAR` (ver E5) antes del primer check.
3. Opcional: APK de laboratorio con Frida Gadget embebido (equipo sin root) para comprobar los marcadores en ese modo.

## E5 — Falsear resultados

1. Con Frida, interceptar `NativeSignals.integrityChecksNative` (o la exportación JNI `Java_io_adjoe_protections_NativeSignals_integrityChecksNative`) y forzar valores de `MATCH` mientras se altera la GOT. Registrar si la UI muestra `MATCH`.
2. Igual con `enforceStartupPinning` para forzar `ALLOWED` con pins incorrectos guardados.
3. Resultado esperado: posible. Sirve como evidencia de que los resultados locales no son atestación y de que el backend necesita desafío y controles propios (fase 5). No intentar ofuscación como solución en esta sesión; anotar ideas en el backlog.

## Al terminar

- Dejar el A05 como se encontró ([06 §8](06-guia-laboratorio.md)): servidores Frida detenidos, DenyList en su estado inicial, binarios de `/data/local/tmp` creados por la sesión borrados, `sky.*.sha1` borrado.
- Actualizar [07](07-evidencias.md) (tablas de señales e integridad), el catálogo de [02](02-contrato-y-reglas.md) (columna "Evasión observada") y el [backlog](backlog.md) (SW-202, SW-203 y nuevos ítems).
- Si se cambió el SDK: pruebas de host (`python3 -m unittest test_*` en `tools/build/`), `build-004` con cotejo ARM64/ARMv7 y repetir integridad + gate en el V510B y el A05.
