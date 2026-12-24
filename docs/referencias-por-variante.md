# Referencias para debug y release ARM64

Cada compilación de `libtarget.so` necesita sus propias referencias. En esta versión los encabezados debug están en `android/app/src/main/cpp/integrity/generated/` y los release en su subdirectorio `release/`. Los generadores aceptan `--variant debug` o `--variant release`; por defecto generan debug. La etiqueta describe el ELF del que se generó la referencia, pero no autentica la identidad de la biblioteca cargada.

Gradle indica explícitamente a CMake qué variante construir. El verificador acepta una referencia solo para ARM64 cuando esa selección coincide con `NDEBUG`; en una configuración no admitida devuelve `ERROR`. `assembleDebug` y `assembleRelease` ejecutan el verificador de referencias contra el APK que produce cada tarea; si las referencias no coinciden, la compilación falla. Como en el flujo debug previo, un APK intermedio o antiguo puede permanecer en `build/` aun cuando la tarea falle y no debe tratarse como validado.

La selección depende de argumentos CMake heredables y de `NDEBUG`, no de una comprobación autenticada de la variante Android. `profile` devolvió `ERROR` en la configuración probada, pero otros tipos de compilación o cambios de Gradle podrían heredar argumentos distintos; deben revisarse y validarse por separado. El APK release de este laboratorio sigue firmado con la clave debug configurada en Gradle y no es un artefacto de producción.

## Actualizar referencias

Examinar primero la razón del cambio y el artefacto intermedio. Para release, desde la raíz del proyecto:

```sh
python3 tools/build/generate_f06_reference.py build/app/outputs/apk/release/app-release.apk --variant release --output android/app/src/main/cpp/integrity/generated/release/f06_reference.h
python3 tools/build/generate_f07_reference.py build/app/outputs/apk/release/app-release.apk --variant release --output android/app/src/main/cpp/integrity/generated/release/f07_reference.h
python3 tools/build/generate_f08_reference.py build/app/outputs/apk/release/app-release.apk --variant release --output android/app/src/main/cpp/integrity/generated/release/f08_reference.h
flutter build apk --release --no-pub
```

Recompilar y exigir que la validación pase contra ese APK final. Para debug se usa el procedimiento descrito en [verificación debug](verificacion-referencias-debug.md). La actualización no se ejecuta automáticamente: aceptar una nueva referencia sin revisar su procedencia puede normalizar un artefacto incorrecto.

## Resultados observados

El 24-12-2026, tras incorporar la selección de variante, cambiaron los ELF de ambas compilaciones y Gradle rechazó los encabezados anteriores. Tras generar y revisar las referencias con los nuevos APK, ambas compilaciones pasaron. El ELF debug tiene SHA-256 `ede778dd158a0fd49ad8590998864a4d96b30bc18f680a8bfbb9633f34073755`; el release, `dd1e21e49770b0dbf2d1c84ef45ea12cbfc2f019d9e4c33910389c39513588c6`. Son identificadores de esos artefactos, no pruebas de autenticidad.

En el emulador Android 13 ARM64, release sin instrumentación mostró `MATCH/MATCH/MATCH` al iniciar y después permitió la operación local simulada tras una comprobación nueva. [Captura](evidence/F10/release-match-permitida.png). Un APK `profile`, para el que no se preparó referencia, devolvió [ERROR/ERROR/ERROR](evidence/F10/profile-no-referencia.png). Una prueba con los verificadores de build rechazó las referencias release para el APK debug y viceversa. Un ensayo posterior de un hook de observación en la función propia produjo `MISMATCH/MISMATCH/MATCH` y bloqueo de la operación; [F10](fundamentals/F10.md) registra la restauración y los límites. No se han validado todas las técnicas, otras ABI ni dispositivos físicos.

La verificación de build compara encabezados fuente con el ELF del APK y depende de la recompilación correcta de CMake; no verifica la integridad de `libintegrity.so`, no protege las referencias y no evita que se omitan tareas de Gradle. En ejecución, `MISMATCH` sigue indicando una diferencia observada, no una causa identificada. Una política de respuesta debe considerar fallos operativos y falsos positivos.
