# 04 — Verificación de integridad (F06–F08)

Cubre SW-301 a SW-305. Evidencias en [07](07-evidencias.md). Fundamentos del laboratorio original en `docs/fundamentals/`.

## Qué comprueba

`libadjoe_integrity.so` verifica regiones de `libadjoe_protection.so` en memoria contra referencias derivadas del ELF **exacto** empaquetado.

| Check | Región | Comparación |
|---|---|---|
| `FUNCTION_CODE` (F06) | Bytes de `security_check_tracer_pid` | SHA-256 en memoria contra el ELF de referencia |
| `EXECUTABLE_SEGMENTS` (F07) | Cada `PT_LOAD` ejecutable respaldado por archivo | SHA-256 por segmento tras validar dirección, tamaño, permisos y desplazamiento |
| `GOT_REFERENCES` (F08) | Slots `JUMP_SLOT` de `clock_gettime` y `open` | Puntero observado contra el símbolo resuelto en `libc.so` |

- Lectura con `process_vm_readv` del propio proceso; límites de 4 KiB por función, 16 MiB por segmento y 8 segmentos. SHA-256 por `MessageDigest` vía JNI.
- `dl_iterate_phdr` se excluyó del allowlist de F08: en el AVD su destino no pertenecía a `libc.so`.
- La función y el segmento cubren los mismos bytes: un cambio en la función da F06 y F07 `MISMATCH`. No sumarlos como independientes.
- `verifyIntegrity()` no se ejecuta solo: la app lo invoca. Sin referencias devuelve `UNAVAILABLE`, nunca `MATCH`.

## Manifiesto y referencias

Manifiesto ARM64: [`adjoe-integrity-reference-v1.json`](../../tools/build/manifests/adjoe-integrity-reference-v1.json) (un objetivo, una función, relocación AArch64 `JUMP_SLOT` 1026 con addend cero, slots dentro de un `PT_LOAD` legible).

| ABI | Generador | Verificador | Estado |
|---|---|---|---|
| `arm64-v8a` | `generate_integrity_references.py` (F06/F07/F08) | `verify_adjoe_apk.py` | Validado en AVD y equipo físico. |
| `armeabi-v7a` | `generate_armv7_references.py` (ELF32, Thumb, `R_ARM_JUMP_SLOT`) | `verify_armv7_references.py` | Experimental; validado en dos equipos físicos. Sin `--enable-armv7` se empaqueta un stub `UNAVAILABLE`. |

Los headers se pasan a Gradle con `-PadjoeIntegrityReferenceDir` y `-PadjoeArmv7IntegrityReferenceDir`. El build necesita dos etapas (ELF de protección → referencias → verificador), automatizadas por `build_adjoe_example.py`; ver [05](05-pipeline-y-distribucion.md).

En el ELF ARMv7 y ARM64 actuales el primer `PT_LOAD` ejecutable empieza en el desplazamiento 0, por lo que F07 incluye el encabezado ELF.

## Alteración controlada (laboratorio)

`tools/lab/adjoe_integrity_device_tamper.py` (+ `.js`) altera un punto cubierto en la app de ejemplo, ejecuta un comando mientras está alterado (por ejemplo, pulsar **Verificar integridad**) y restaura. Requiere equipo con root y frida-server de la misma versión mayor que el cliente Python.

| Modo | Punto alterado | Método | Esperado |
|---|---|---|---|
| `function` | Primer byte de `security_check_tracer_pid` | Escritura como root en `/proc/<pid>/mem` | F06 y F07 `MISMATCH` |
| `segment` | Byte 9 de `e_ident` (relleno, fuera de F06) | Igual | Solo F07 `MISMATCH` |
| `got` | Slot `clock_gettime` → `open` | `mprotect` de la página RELRO `r--` → `rw-` → `r--` | Solo F08 `MISMATCH` |

```sh
python3 tools/lab/adjoe_integrity_device_tamper.py function \
  --device SERIAL --reference-dir /ruta/build/references-armv7/generated/release \
  --run '~/adjoe-lab/ui.sh tap "Verificar integridad"; sleep 2; ~/adjoe-lab/ui.sh dump'
```

**Por qué `/proc/<pid>/mem`:** en Android con SELinux en modo enforcing, una página de código ya modificada no puede volver a `r-x` con `mprotect` (execmod). Escribir por `mprotect` dejaba la página en `rw-` sin ejecución y la app podía fallar al ejecutar ese código. La escritura como root por `/proc/<pid>/mem` conserva `r-x`. Si una prueba deja la página sin ejecución, reiniciar la app.

Los scripts antiguos `adjoe_integrity_manual_tamper.py`, `f07_manual_hook.py` y `f08_manual_hook.py` apuntan al AVD y al laboratorio `libtarget.so`.

## Límites

- Detecta cambios en las regiones cubiertas en el instante del check; no detección continua, no hooks anteriores al primer check, no protección del propio verificador.
- Un atacante puede alterar `libadjoe_integrity.so` o la respuesta Kotlin/Dart. El resultado no es una atestación ante el backend.
- El SHA-256 del ELF identifica los bytes de build pero no autentica el artefacto; la presencia del digest en el verificador no demuestra que todas las referencias estén compiladas (SW-304).
- SW-305 (identidad de archivo, hash ELF y certificado como observaciones separadas) no está iniciado.
- Un solo objetivo y una función por manifiesto; falta multiapp/flavor.
