# Comprobación de referencias del APK debug

**Ampliación posterior:** también se verifica `assembleRelease` con referencias propias de release ARM64. Consulte [referencias por variante](referencias-por-variante.md); las secciones siguientes describen el flujo debug.

El módulo supervisa regiones y referencias concretas de `libtarget.so`. Sus tres encabezados se generan desde el ELF incluido en el APK: si se reutilizan con otra compilación, una diferencia legítima puede aparecer como `MISMATCH`. Ahora `assembleDebug` ejecuta al final `verifyDebugIntegrityReferences`, que extrae los datos del APK debug y comprueba que los tres encabezados del proyecto coincidan byte a byte con lo que producirían los generadores. Si falta el APK o un encabezado, el formato no se puede procesar o existe una diferencia, la tarea y la compilación fallan.

```sh
flutter build apk --debug --no-pub
python3 tools/build/verify_debug_references.py build/app/outputs/flutter-apk/app-debug.apk
python3 -m unittest discover -s tools/build -p 'test_verify_debug_references.py' -v
```

El verificador usa Python 3 y solo la biblioteca estándar; regenera en un directorio temporal y no modifica encabezados. El APK que valida Gradle es `build/app/outputs/apk/debug/app-debug.apk`; en la compilación ensayada coincide byte a byte con la copia que Flutter publica en `build/app/outputs/flutter-apk/app-debug.apk`. Los generadores son los mismos de F06–F08, con las limitaciones de ELF documentadas allí.

## Cómo actualizar una referencia

Cuando cambie la biblioteca objetivo y falle el chequeo, revisar la causa y el artefacto antes de actualizar. El ensamblado crea el APK de Gradle **antes** de ejecutar la comprobación; si esta falla, ese archivo es solo un artefacto intermedio no validado y no debe distribuirse. Una vez inspeccionado, desde la raíz del proyecto:

```sh
python3 tools/build/generate_f06_reference.py build/app/outputs/apk/debug/app-debug.apk --output android/app/src/main/cpp/integrity/generated/f06_reference.h
python3 tools/build/generate_f07_reference.py build/app/outputs/apk/debug/app-debug.apk --output android/app/src/main/cpp/integrity/generated/f07_reference.h
python3 tools/build/generate_f08_reference.py build/app/outputs/apk/debug/app-debug.apk --output android/app/src/main/cpp/integrity/generated/f08_reference.h
flutter build apk --debug --no-pub
```

La segunda compilación debe finalizar correctamente: de lo contrario, las referencias no coinciden con el APK resultante. Si los bytes del objetivo cambian durante la recompilación, investigar la falta de reproducibilidad antes de repetir. La actualización de una referencia es una decisión explícita, no debe hacerse automáticamente ante cualquier diferencia.

## Evidencia y alcance

El 24-12-2026 la app principal compiló con las tres referencias correctas. En la segunda app temporal se colocó la referencia F07 de otro APK: la tarea mostró `ERROR: f07_reference.h no corresponde al APK final` y Flutter terminó con código 1. Se restituyó la referencia específica de esa segunda app y la compilación terminó con las tres coincidencias. Las pruebas automatizadas también rechazaron encabezados ausentes o alterados y APK inexistente o inválido. El control positivo en Android sigue en las pruebas de integración.

Tras ejecutar las pruebas de integración, una compilación release falló porque el registrante generado seguía incluyendo `integration_test`; tras `flutter clean`, release volvió a compilar. Esta incidencia ya se había observado en F06 y no se ha corregido aquí. Después se compiló de nuevo debug y sus tres referencias coincidieron.

Esta tarea está conectada al flujo `assembleDebug` y al APK debug ARM64 con la ruta indicada; no valida `release`, bundles, salidas de otras variantes, ni impide ejecutar otras tareas de Gradle o desactivar explícitamente la verificación. En un fallo pueden quedar APK antiguos o intermedios en `build/`: solo deben usarse los resultados de una compilación exitosa. El chequeo compara encabezados fuente regenerados con el ELF empaquetado y depende del seguimiento de dependencias de Gradle/CMake para recompilar `libintegrity.so`; no autentica el verificador compilado ni verifica la identidad del ELF en ejecución. Tampoco permite afirmar que un `MISMATCH` en memoria sea necesariamente un hook: un cambio de memoria y una referencia incorrecta deben investigarse según el contexto. La referencia, el pipeline y el verificador no son una raíz de confianza por sí solos.
