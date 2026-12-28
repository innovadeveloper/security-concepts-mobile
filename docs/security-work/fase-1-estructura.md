# Fase 1 — estructura distribuible

**Estado:** implementación inicial en curso. Aplica el [contrato aprobado](contrato-v1.md). El mínimo aprobado es Android 10 (API 29).

## Distribución propuesta

```text
BeexAPP ──► plugin Flutter ──► AAR Android ──► JNI ──► libadjoe_protection.so
App Android nativa ──────────► AAR Android ──► JNI ──► libintegrity.so
```

El AAR incluye fachada Kotlin en `io.adjoe.protections`, puente JNI y una versión de cada biblioteca por ABI soportada. El plugin Dart transporta solicitudes y respuestas mediante un canal de plataforma y no replica las reglas de seguridad. El consumidor Android nativo usa la misma fachada. El `applicationId` de cada app es independiente del namespace del SDK.

## Entregables de SW-101–104

1. Módulo Android con fachada Kotlin asíncrona, ciclo `initialize`/`close`, capacidades y resultados versionados. En fase 1 los checks aún no implementados devuelven `UNAVAILABLE`, nunca `CLEAR` o `MATCH` ficticio.
2. Bibliotecas nativas empaquetadas para `armeabi-v7a` y `arm64-v8a`; los stubs no se presentan como verificadores funcionales. No trasladar las referencias ARM64 del laboratorio a ARMv7.
3. Plugin Flutter con modelos tipados y un ejemplo de inicialización, solicitud y cierre; cambios acotados para no alterar el laboratorio F06–F10.
4. Consumidor Android mínimo separado que usa el AAR y comprueba el mismo contrato; no necesita interfaz de producción.
5. Documentación de build, versiones, errores de carga, ciclo de vida y empaquetado. Identificar conflictos de clases o bibliotecas duplicadas con SDKs del consumidor.

## Secuencia y verificación prevista

Implementar primero el módulo y modelos; añadir luego el puente nativo, plugin y consumidor. Comprobar debug/release por ABI acordada, carga de bibliotecas, mapeo de errores, cierre repetido y que checks sin implementar sean `UNAVAILABLE`. Comprobar el contenido del AAR y las bibliotecas del APK final de ambos consumidores. Una build exitosa no demuestra soporte efectivo en todas las versiones Android.

La fase 1 no ejecuta señales de root ni modifica la política de pagos. La portabilidad a Android nativo se valida con su propio consumidor; el plugin Flutter no es necesario en esa app. Las referencias y su comprobación en CI corresponden a la fase 3.

## Avance de empaquetado

La app de ejemplo Flutter compiló en release y el APK contiene `libadjoe_protection.so` y `libadjoe_integrity.so` tanto en `arm64-v8a` como en `armeabi-v7a`. Son stubs: la presencia de los archivos no demuestra que las verificaciones estén implementadas ni que ejecuten en ARMv7. El APK de ejemplo usa la configuración de firma debug de la plantilla, por lo que no es un artefacto de producción.

La fachada `SecuritySdk` y los stubs nativos están en `packages/adjoe_security_android`, que genera un AAR release sin imports de Flutter. El adaptador Flutter depende del artefacto Maven `io.adjoe.protections:security-android:0.1.0`; el ejemplo utiliza un repositorio local de desarrollo y su prueba de integración pasó en ARM64. Ya no comparte fuentes mediante enlaces simbólicos. Falta definir el repositorio de distribución, la publicación versionada y la configuración de los consumidores fuera de este repositorio.

Actualización: el [consumidor nativo de ejemplo](../../packages/adjoe_security_android/native-example/README.md) compiló usando el AAR release, se instaló en Android 13 emulado ARM64 y mostró la identidad del paquete tras inicializar. `PACKAGE_IDENTITY` devolvió `UNAVAILABLE` porque no se configuró identidad esperada. Este resultado valida ese flujo, no verifica las bibliotecas nativas stub ni la ejecución en ARMv7.

El consumidor nativo se actualizó después para resolver `io.adjoe.protections:security-android:0.1.0` desde el mismo repositorio Maven local de desarrollo que Flutter. Compiló en debug y, en el emulador Android 13 ARM64, mostró `PACKAGE_IDENTITY: UNAVAILABLE` con la identidad observada al no tener referencia configurada. Los metadatos POM declaran la dependencia Kotlin y el AAR contiene ambas bibliotecas stub para ambas ABI. El ejemplo Flutter compiló release consumiendo Maven local después de `flutter clean`; no se ejecutó ese APK release.

## Pendiente para fijar el build

- Verificar el SDK en Android 10 (API 29) y en las demás versiones de la matriz; el mínimo aprobado es API 29.
- Registrar qué dispositivo Android físico está disponible para probar ARMv7 y ARM64. Si no hay ARMv7 físico, distinguir build exitosa de prueba de ejecución.
- Decidir ubicación final del SDK y consumidor de ejemplo en el repositorio y versión inicial de publicación interna.

Los detalles de protocolos MQTT y backend no bloquean la estructura del SDK; se resuelven en las fases del piloto de pagos.
