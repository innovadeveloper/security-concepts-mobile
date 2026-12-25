# F10.08 — Diseño de diagnóstico de referencia

Estado: implementación experimental parcial, validada en un caso normal debug ARM64. Objetivo: identificar discrepancias entre la referencia incorporada y el ELF instalado, conservando por separado el resultado de la comparación de memoria.

## Datos y procedencia

Avance: `generate_f06_reference.py` incluye el SHA-256 completo del ELF como campo separado `kReferenceElfSha256`. La función nativa `integrity_reference_elf_sha256()` devuelve ese valor o null si la configuración no está soportada. `IntegrityService.checkInstalledIdentity()` consulta mediante un canal Android una comparación separada de los tres resultados de memoria. El nombre de la biblioteca lo proporciona el cargador; si identifica una entrada `lib/arm64-v8a/libtarget.so` en el APK base o un split instalado, se calcula el SHA-256 de la entrada. Para un archivo extraído se exige su ubicación en el directorio nativo de la aplicación. Rutas no reconocidas o errores producen `INDETERMINADO`.

El 25-12-2026 `flutter test integration_test/lab_test.dart -d emulator-5554` pasó las dos pruebas: tras cargar `libtarget.so`, la identidad dio `COINCIDE` y los controles de memoria `MATCH/MATCH/MATCH` en debug, Android 13 ARM64. También pasaron `flutter build apk --debug --no-pub` y `flutter analyze --no-pub`. Aún no se han probado referencia incompatible en ejecución, archivo extraído, split, errores ni release. El nombre y la ruta del cargador se comparan con rutas canónicas de instalación, pero no se valida inode/offset ni se obtiene una instantánea atómica: la asociación y la confianza son limitadas. El canal está registrado por `MainActivity`, por lo que otra app consumidora deberá integrar el canal antes de usar esta API; la comparación es experimental y no autentica el archivo ni el proceso.

Una prueba unitaria adicional simula las respuestas del canal y verifica el mapeo Dart de `COINCIDE`, `REFERENCIA_INCOMPATIBLE`, `INDETERMINADO`, respuesta desconocida y excepción. No ejerce la comparación Kotlin con un ELF incompatible. El 25-12-2026 pasaron nueve pruebas unitarias de fachada/controlador. Tras limpiar el registrador generado por la prueba de integración, `flutter build apk --release` compiló y validó las tres referencias release; no se ejecutó la nueva comprobación de identidad en release.

Tras añadir el campo, las compilaciones debug y release ARM64 pasaron la verificación de los tres encabezados contra sus APK finales; las cuatro pruebas de `test_verify_debug_references` también pasaron. Se verificó compilación, no una llamada al nuevo símbolo en Android ni una comparación en ejecución.

El 24-12-2026 se arrancó directamente el emulador `Pixel_6_Pro_API_33_WithoutGoogle` y se ejecutó `flutter test integration_test/integrity_test.dart -d emulator-5554`: pasó la prueba, incluida la lectura del símbolo nativo y la comparación de los 64 caracteres del resumen debug esperado. La prueba confirma el valor de la referencia incorporada; no compara el archivo instalado. No se ha validado todavía el caso de configuración no soportada.

Observación adicional en ese emulador: después de instalar el APK debug generado por la prueba de integración, `/proc/<pid>/maps` mostró un mapeo ejecutable de `base.apk` con offset `0x90d4000`. El encabezado local ZIP de ese APK sitúa los datos de `lib/arm64-v8a/libintegrity.so` en ese mismo offset, sin compresión. Es evidencia de que esta biblioteca se mapea directamente desde el APK en esta ejecución; el mapa no muestra el nombre de la entrada. El offset ZIP de `libtarget.so` era `0x37ac000`, pero no se confirmó un mapeo de destino durante esta observación. Esto justifica resolver contenedor y offset, en vez de abrir una ruta `libtarget.so` supuesta; no es aún un método implementado ni una comprobación de autenticidad.

Con la app debug normal se observó además un mapeo ejecutable de `base.apk` en `0x37ac000`, el mismo offset de los datos de la entrada ZIP ARM64 `libtarget.so` del APK compilado. La consulta nativa experimental `integrity_target_loader_path` copia el nombre proporcionado por `dl_iterate_phdr` solo si encuentra una instancia y el búfer alcanza; retorna error para entrada inválida, ausencia o ambigüedad. En Android 13 ARM64 `integration_test/lab_test.dart` pasó dos pruebas, incluyendo nombre terminado en `/libtarget.so` y errores para búfer nulo o pequeño. La primera ejecución falló por importaciones Dart ubicadas incorrectamente; corregidas, la segunda pasó. No se probó ausencia ni duplicación en ese ensayo. El nombre del cargador no se ha asociado aún al archivo ni autentica su contenido.

1. Al generar cada conjunto de referencias, guardar el SHA-256 del ELF completo utilizado, su ABI y la variante. El resumen identifica ese artefacto; por sí solo no demuestra autenticidad.
2. En ejecución, localizar la instancia única de `libtarget.so` cargada. Obtener la ruta real de su contenedor y entrada ABI: puede ser un archivo extraído o una entrada dentro del APK base o de un split. Resolver el origen exacto mediante las rutas de la aplicación y la información de carga; no seleccionar simplemente la primera biblioteca con el mismo nombre. Si no se puede asociar con certeza la instancia cargada a un archivo, devolver `INDETERMINADO`.
3. Leer y calcular el resumen de los bytes completos de esa entrada ELF instalada. Compararlos con el resumen incluido en la referencia correspondiente; comprobar también ABI y variante disponible. Gestionar errores de lectura, bibliotecas múltiples y APK divididos de forma explícita.
4. Ejecutar por separado los controles existentes de función, segmento y referencias GOT. La identidad del ELF instalado no sustituye estas comprobaciones.

## Interpretación

| Identidad del ELF instalado | Memoria | Diagnóstico admisible |
| --- | --- | --- |
| Coincide | `MATCH` | El archivo instalado coincide con la referencia y las regiones examinadas coinciden en el momento de la lectura. |
| Coincide | `MISMATCH` | Hay una diferencia en memoria respecto de la referencia; investigar relocaciones, integración e instrumentación. La causa no está identificada. |
| No coincide | Cualquier resultado | `REFERENCIA_INCOMPATIBLE`: el archivo instalado y la referencia discrepan; no atribuir por ello la diferencia de memoria a un hook. El archivo o la referencia también podrían haberse alterado. |
| No verificable | Cualquier resultado | `INDETERMINADO` para identidad, conservando por separado el resultado de memoria. No convertir errores en `MATCH`. |

Esta clasificación describe las evidencias disponibles, no una prueba de intención. Puede haber diferencias en archivo y memoria a la vez. La comprobación de GOT tiene sus propias expectativas para destinos y no compara el ELF completo byte por byte.

## Validación necesaria

- Repetir CP08 con referencias propias y ajenas, sobre el mismo ELF y otra compilación, en debug y release ARM64. Registrar los resultados de identidad y de cada control de memoria.
- Verificar archivo extraído, biblioteca cargada desde APK y split APK cuando estén disponibles. Simular origen ambiguo o lectura fallida y exigir `INDETERMINADO`.
- En el laboratorio propio, modificar una región supervisada solo en memoria tras comprobar que el ELF instalado coincide: esperar identidad coincidente y `MISMATCH` en los controles afectados. Restaurar y comprobar nuevamente.
- Repetir con una referencia incompatible y cambios en memoria simultáneos para confirmar que ambas señales se preservan. Medir duración y consumo sin trasladar la lectura al hilo de interfaz.
- Cubrir reinicios, actualización de app y cambios de ABI soportada. Hoy solo hay referencias validadas para `arm64-v8a`; ARMv7 requiere artefactos, referencias y pruebas propias.

## Límites de confianza

La referencia, la lectura del archivo y el verificador viven en el mismo proceso y pueden ser alterados. La coincidencia del archivo no garantiza que sea auténtico ni que sus páginas en memoria no hayan cambiado; tampoco elimina cambios entre el instante de lectura y la operación posterior. Para una decisión de producción se necesita una raíz de confianza y validación externa apropiadas, además de considerar las limitaciones de disponibilidad y errores. No se debe tomar una referencia nueva automáticamente como válida ante una discrepancia.

## Comprobación de build (24-12-2026)

El APK debug inicialmente presente en `build/` fue rechazado por los tres encabezados; su procedencia no se determinó y no se regeneraron referencias. Tras compilar el árbol actual, `assembleDebug` verificó los tres encabezados. La primera compilación release falló por el registrador generado de `integration_test`; `flutter clean` seguido de `flutter build apk --release` produjo un APK cuyos tres encabezados pasaron. Se recompiló debug después de la limpieza y volvió a pasar.

Con ambos APK presentes, `python3 -m unittest test_verify_debug_references` ejecutado en `tools/build` pasó 4 pruebas, incluidas las de referencias incompatibles y variantes cruzadas. Esto valida la comprobación durante la compilación; no implementa ni prueba identidad del ELF instalado en ejecución. La ejecución inicial del unittest desde la raíz falló por la ruta de importación y se corrigió ejecutándolo desde su directorio.
