# Manifiesto de referencias de integridad v1

El manifiesto específico del SDK está en [`adjoe-integrity-reference-v1.json`](../../tools/build/manifests/adjoe-integrity-reference-v1.json). Apunta a `libadjoe_protection.so` ARM64, al símbolo nativo `security_check_tracer_pid`, a todos sus segmentos ejecutables respaldados por archivo y a las referencias GOT `clock_gettime` y `open` del proveedor `libc.so`.

## Qué comprueba cada señal

| Check | Región observada | Comparación |
| --- | --- | --- |
| `FUNCTION_CODE` | Bytes de `security_check_tracer_pid` | SHA-256 de la función en memoria contra los bytes del ELF de referencia |
| `EXECUTABLE_SEGMENTS` | Cada `PT_LOAD` ejecutable y respaldado por archivo | SHA-256 por segmento, después de validar dirección, tamaño, permisos y desplazamiento |
| `GOT_REFERENCES` | Slots `JUMP_SLOT` de `clock_gettime` y `open` | Puntero observado contra el símbolo resuelto en `libc.so` |

El manifiesto exige exactamente una función definida, símbolos GOT seleccionados presentes una vez, relocación AArch64 `JUMP_SLOT` (`1026`), addend cero y slots dentro de un `PT_LOAD` legible. F08 ignora las demás importaciones PLT. Se descartó `dl_iterate_phdr` del allowlist porque en el AVD su destino resuelto no pertenecía al proveedor declarado `libc.so`; dejarlo habría producido `ERROR` incluso con la GOT intacta.

F06 y F07 leen memoria con `process_vm_readv` sobre el proceso actual. Las longitudes se validan contra los metadatos ELF y se limitan a 4 KiB para la función y 16 MiB por segmento; el manifiesto limita a ocho segmentos. El cálculo SHA-256 usa `MessageDigest` por JNI. F08 valida que cada slot esté dentro de una región legible y que el destino resuelto pertenezca al proveedor esperado.

## Integración en el SDK

`SecuritySdk.verifyIntegrity()` devuelve los estados separados de F06, F07 y F08, además del estado agregado, motivo y duración. En el APK sin referencias configuradas responde `UNAVAILABLE`; no interpreta la ausencia de referencias como `MATCH`. El AAR ARMv7 incluye por ahora el stub `UNAVAILABLE`. El verificador no se ejecuta automáticamente en cada petición: la app lo invoca explícitamente. El gate de pinning es una API distinta.

Para construir la biblioteca real de integridad, `ADJOE_INTEGRITY_REFERENCE_DIR` debe apuntar a un directorio con headers generados para la variante. Sin esa ruta el AAR lleva el stub. Los headers de referencia se deben derivar del ELF exacto empaquetado en el APK/AAB y regenerarse cuando cambie ese ELF.

## Evidencia actual

El APK debug del ejemplo se compiló con referencias obtenidas del ELF empaquetado de `libadjoe_protection.so`; la tarea Gradle validó F06, F07 y F08 contra ese mismo artefacto. En `emulator-5554` ARM64, al pulsar **Verificar integridad**, la UI reportó los tres checks en `MATCH`, estado agregado `MATCH` y duración de 11 ms.

Se mantuvo cada alteración temporal mientras se pulsaba el botón de la UI:

| Mutación | F06 función | F07 segmento | F08 GOT | Restauración |
| --- | --- | --- | --- | --- |
| Un byte de `security_check_tracer_pid` | MISMATCH | MISMATCH | MATCH | los tres MATCH; página volvió a `r-x` |
| Un byte de `PT_LOAD` ejecutable fuera de la función | MATCH | MISMATCH | MATCH | los tres MATCH; página volvió a `r-x` |
| Slot GOT de `clock_gettime` apuntado temporalmente a `open` | MATCH | MATCH | MISMATCH | los tres MATCH; página volvió a `r--` |

La mutación de segmento se hizo en un byte del encabezado ELF mapeado, fuera del rango de F06 y dentro del segmento cubierto por F07. Las herramientas de prueba conservan el byte y permisos previos y los restauran incluso al interrumpirse con Ctrl-C. Esto demuestra la separación de los checks para estas tres mutaciones en AVD ARM64 debug; no verifica detección continua, arranque con hook previo, protección del propio verificador, otra app ni ARMv7. En el APK release del mismo ejemplo, la UI también reportó los tres checks en `MATCH` (23 ms); el ELF objetivo debug/release tuvo el mismo SHA-256 en esta compilación. Las mutaciones controladas se ejecutaron en debug.

El generador agregado produce y coteja los tres headers en una operación:

```sh
python3 tools/build/generate_integrity_references.py \
  packages/adjoe_protections/example/build/app/outputs/flutter-apk/app-debug.apk \
  --variant debug \
  --manifest tools/build/manifests/adjoe-integrity-reference-v1.json \
  --output-dir /private/tmp/adjoe-integrity-references
```

Para release se usa `--variant release` con el APK release final. El APK release del ejemplo se generó después de añadir `releaseImplementation(project(":integration_test"))` al harness Android para resolver la referencia de su registrante generado. Tanto debug como release se cotejaron contra el ELF final empaquetado.

Para incorporar la comprobación al pipeline, conserva los headers que se usaron para compilar el AAR y verifica el APK final con ellos, sin regenerarlos en ese paso:

```sh
python3 tools/build/verify_adjoe_apk.py RUTA_AL_APK_FINAL \
  --variant release \
  --manifest tools/build/manifests/adjoe-integrity-reference-v1.json \
  --reference-dir RUTA_A_HEADERS_DEL_BUILD
```

El comando falla si los headers difieren de los generados a partir del APK, falta una biblioteca, se identifica el stub conocido o el verificador no contiene el digest del ELF objetivo. La presencia de ese digest no demuestra que todos los headers se incorporaron realmente al binario. El pipeline todavía debe conectarse y preservar las referencias como artefactos del build; los splits AAB aún no están cubiertos.

## Límites y siguiente trabajo

El manifiesto v1 acepta solo `arm64-v8a`, un objetivo por manifiesto y referencias por variante. No hay una canalización que genere y archive manifiestos para múltiples apps/ABI/flavors, ni verificación de todos los splits AAB. El SHA-256 del ELF generado identifica los bytes de build, pero no autentica por sí mismo el artefacto ni demuestra que el ELF cargado sea el firmado por el publicador. SW-303 y SW-304 cubren la automatización pendiente; SW-305 separará hash, ubicación y certificado de firma.
