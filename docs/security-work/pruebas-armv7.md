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

Los scripts de verificación de entrega de AAB y perfiles todavía requieren adaptación y ensayos ARMv7. El cotejo estático de un digest dentro del verificador no demuestra que todas las referencias se hayan incorporado correctamente ni sustituye la ejecución.
