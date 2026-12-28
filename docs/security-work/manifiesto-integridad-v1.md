# Manifiesto de referencias de integridad v1

La configuración compartida de F06, F07 y F08 vive en [`reference-manifest-v1.json`](../../tools/build/reference-manifest-v1.json). Los generadores la validan antes de abrir el APK. El esquema v1 permite elegir biblioteca/ABI, símbolo de función, política y límites de segmentos, símbolos GOT, tipo de relocación y biblioteca proveedora.

## Flujo

Los generadores extraen el ELF indicado desde el APK final, validan arquitectura y límites, y escriben sus headers `generated/f06_reference.h`, `f07_reference.h` y `f08_reference.h`. Cada header incluye el nombre del módulo objetivo; F08 también incluye el proveedor. Los verificadores nativos usan esos valores generados para localizar la biblioteca y resolver el proveedor, en vez de comparar siempre con `libtarget.so` y `libc.so` codificados en C++.

Gradle ejecuta `tools/build/verify_debug_references.py` al terminar `assembleDebug` y su variante release al terminar `assembleRelease`. La verificación vuelve a generar referencias temporales desde el APK y compara el resultado con los headers seleccionados. Si no coinciden, la tarea de ensamblado falla. El manifiesto predeterminado es `tools/build/reference-manifest-v1.json`; también se puede indicar con `--manifest` al invocar los scripts directamente.

Comandos para regenerar referencias debug después de revisar el APK final:

```sh
python3 tools/build/generate_f06_reference.py build/app/outputs/flutter-apk/app-debug.apk \
  --output android/app/src/main/cpp/integrity/generated/f06_reference.h \
  --manifest tools/build/reference-manifest-v1.json
python3 tools/build/generate_f07_reference.py build/app/outputs/flutter-apk/app-debug.apk \
  --output android/app/src/main/cpp/integrity/generated/f07_reference.h \
  --manifest tools/build/reference-manifest-v1.json
python3 tools/build/generate_f08_reference.py build/app/outputs/flutter-apk/app-debug.apk \
  --output android/app/src/main/cpp/integrity/generated/f08_reference.h \
  --manifest tools/build/reference-manifest-v1.json
python3 tools/build/verify_debug_references.py build/app/outputs/flutter-apk/app-debug.apk \
  --manifest tools/build/reference-manifest-v1.json
```

El generador v1 todavía acepta únicamente `arm64-v8a`, símbolos de función con formato C, segmentos ejecutables respaldados por archivo y entradas AArch64 `JUMP_SLOT` con addend cero. No es todavía un sistema multiapp ni admite rangos arbitrarios de memoria. ARMv7, varios targets por app, varios manifiestos por flavor y migración de las pruebas F06–F08 a un paquete SDK distribuible quedan fuera de este avance.

## Evidencia de este avance

Con el APK debug actual, Gradle validó las tres referencias y `flutter test integration_test/lab_test.dart -d emulator-5554` pasó. La UI informó `MATCH/MATCH/MATCH` en verificaciones de inicio y manuales. Esta evidencia confirma la configuración actual para el laboratorio ARM64 debug; no demuestra soporte de otra ABI, APK ni app.
