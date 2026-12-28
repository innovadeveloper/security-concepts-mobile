# Consumidor Android nativo

Ejemplo Android en Java que consume el AAR local sin Flutter. Desde la raíz del repositorio, construir primero la biblioteca y luego la app con el wrapper del ejemplo Flutter:

```sh
packages/adjoe_protections/example/android/gradlew -p packages/adjoe_security_android publishReleasePublicationToLocalSdkRepository
packages/adjoe_protections/example/android/gradlew -p packages/adjoe_security_android/native-example assembleDebug
adb -s emulator-5554 install -r packages/adjoe_security_android/native-example/app/build/outputs/apk/debug/app-debug.apk
adb -s emulator-5554 shell am start -n io.example.securitydemo/.MainActivity
```

En la pantalla, pulsa **Inicializar** y luego **Recoger señales**. La identidad observada aparece con `UNAVAILABLE/EXPECTED_IDENTITY_NOT_CONFIGURED`, porque este ejemplo no configura un certificado esperado. **Verificar integridad** informa que aún no está implementado. El SDK se cierra cuando se destruye la actividad.

El AAR incluye stubs nativos, no verificaciones de integridad. El ejemplo resuelve Kotlin mediante los metadatos Maven del SDK. El repositorio es local y solo para desarrollo; la publicación remota, release de la app y ejecución ARMv7 siguen pendientes.
