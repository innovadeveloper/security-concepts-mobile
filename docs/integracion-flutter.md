# Integración experimental con Flutter

`IntegrityService` es una fachada Dart tipada sobre el controlador de este laboratorio. Sirve para experimentar con la misma biblioteca objetivo; todavía no es un paquete independiente ni una protección lista para producción. Hay referencias distintas para debug y release Android `arm64-v8a`; otras configuraciones sin referencia seleccionada devuelven `error`.

## Componentes necesarios

Una aplicación experimental que reutilice el código necesita la fachada `lib/integrity/integrity_service.dart`, el controlador `lib/features/lab/integrity_controller.dart`, los bindings en `lib/native_bindings/` y las dos bibliotecas C++ junto con su configuración CMake y encabezados de referencia. La implementación está ligada al nombre `libtarget.so`, al símbolo y rangos de esta biblioteca y a las tres referencias concretas de F06–F08: copiar archivos a otra aplicación no valida automáticamente otra biblioteca ni otra compilación. Deben adaptarse y comprobarse las referencias sobre el APK final como se describe en [F06](fundamentals/F06.md), [F07](fundamentals/F07.md) y [F08](fundamentals/F08.md).

La app Android debe cargar `libintegrity.so` con `System.loadLibrary("integrity")` desde su `MainActivity`, como hace la app de este repositorio. Así se ejecuta `JNI_OnLoad`, que guarda la referencia a `JavaVM` utilizada para SHA-256. Abrirla solo con Dart FFI no realiza esa inicialización JNI: en una prueba con otra app, función y segmento devolvieron `ERROR` hasta configurar la carga desde Android. El control de referencias no usa ese cálculo y devolvió `MATCH` independientemente.

En este proyecto la aplicación carga primero `libtarget.so` mediante `TargetBindings()` y después utiliza la fachada. En otra app, el módulo objetivo debe cargarse antes de verificar. Un ejemplo local con las rutas de este paquete:

```dart
import 'package:runtime_integrity_lab/integrity/integrity_service.dart';
import 'package:runtime_integrity_lab/native_bindings/target_bindings.dart';

final target = TargetBindings(); // Carga la biblioteca propia del laboratorio.
final service = IntegrityService();

Future<void> operacionDePrueba() async {
  final snapshot = await service.check();
  if (snapshot == null || !snapshot.allMatch) {
    // No ejecutar la operación local simulada.
    return;
  }
  // La app puede continuar con su operación local de prueba.
}
```

`IntegritySnapshot` expone `function`, `segment` y `references` como `IntegrityStatus.match`, `.mismatch` o `.error`, además de `checkedAt` y `elapsed` del conjunto. `null` indica una comprobación cancelada o no disponible, por ejemplo en segundo plano; tampoco debe tratarse como éxito. La fachada no recibe ni ejecuta la operación y no elimina la ventana temporal entre comprobación y uso. No almacena ni autentica resultados de forma segura.

El propietario debe llamar a `setForeground(false)` al pasar a segundo plano y a `setForeground(true)` al reanudar; el controlador solicita una comprobación al reanudar. Llamar a `dispose()` cuando ya no se use. Si se inyecta un `IntegrityController` existente, quien lo inyecta conserva su propiedad y debe liberarlo. La API presupone primer plano al construirse; sincronizar ese estado con el ciclo de vida real antes de llamar a `check()`. No existe un límite estricto de ejecución de una llamada nativa síncrona.

## Validación

```sh
flutter test test/integrity_service_test.dart test/integrity_controller_test.dart
flutter test integration_test -d emulator-5554
flutter analyze --no-pub
```

Las pruebas unitarias usan resultados simulados; la prueba de integración ejecuta los controles nativos debug del laboratorio en el emulador. Una segunda app temporal `dev.runtimeintegritylab.f10_consumer` se compiló con el mismo código nativo y mostró `MATCH/MATCH/MATCH` tras cargar JNI y generar referencias de su propio APK; el [informe F10](fundamentals/F10.md) documenta el experimento. La app principal también se probó en release ARM64 sin instrumentación y con un hook de observación; quedan pendientes otros escenarios en release, otras ABI y dispositivos físicos. El cálculo de referencia, su autenticidad, actualizaciones, compatibilidad Android y gestión de falsos positivos requieren un diseño específico antes de reutilizarlo fuera del laboratorio.

La app de ensayo usó el [código de pantalla conservado](evidence/F10/consumer-main.txt), copias locales de los módulos Dart y C++, NDK `28.2.13676358`, CMake `3.22.1` y ABI `arm64-v8a`. Para repetirla, crear una app Flutter Android independiente, copiar esos módulos y la pantalla, configurar su Gradle con las mismas versiones y ruta CMake y agregar `System.loadLibrary("integrity")` a su `MainActivity`. Compilar debug, ejecutar los tres generadores `tools/build/generate_f0{6,7,8}_reference.py` sobre el APK de esa app con salidas en sus respectivos encabezados `generated`, volver a compilar y regenerar a archivos temporales para comparar mediante `cmp`. El ELF objetivo no debe cambiar entre la generación y el APK final. La configuración del ciclo de vida de la app temporal es mínima y no constituye un ejemplo completo para producción.
