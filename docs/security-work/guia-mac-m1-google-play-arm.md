# Guía de laboratorio: Mac M1, ARMv7, ARM64 y Google Play

Esta guía levanta el ejemplo Flutter del SDK Android, construye artefactos para `armeabi-v7a` (ARMv7, 32 bits) y `arm64-v8a` (ARM64, 64 bits), y explica cómo comprobar lo que se genera localmente y lo que entrega Google Play. El SDK es un prototipo; ARMv7 tiene integridad experimental y no está validado para producción.

**Tres pruebas diferentes:**

1. Compilar y cotejar el AAR, APK y AAB en la Mac; no requiere Android físico.
2. Ejecutar la app en Android con la ABI elegida; requiere un dispositivo o emulador que pueda ejecutar esa ABI.
3. Instalar desde una pista de Play y comprobar sus APK y su firmante; requiere acceso a Play Console y un dispositivo de pruebas autorizado. Bundletool local simula la selección, pero no demuestra la entrega real de Play.

## 1. Qué carpeta abrir

Abrir la raíz del repositorio en Android Studio o VS Code. Las rutas siguientes son relativas a esa raíz:

| Ruta | Función |
| --- | --- |
| `packages/adjoe_security_android/` | SDK Android, Kotlin, C++ y generación del AAR. |
| `packages/adjoe_protections/` | Plugin Flutter que consume el AAR desde Maven local. |
| `packages/adjoe_protections/example/` | App Flutter que se construye y prueba en esta guía. No es BeexAPP. |
| `tools/build/` | Scripts de compilación, referencias y verificaciones. |
| `tools/build/manifests/adjoe-integrity-reference-v1.json` | Manifiesto de referencias ARM64 del ejemplo. |
| `tools/build/manifests/beex-security-manifest.example.json` | Ejemplo de esquema de política; requiere certificados y clave pública externos. |
| `docs/security-work/backlog.md` | Estado y límites del proyecto. |

El `README.md` de la raíz pertenece al laboratorio inicial; no confundirlo con la app del plugin. El AAR se publica en `packages/adjoe_security_android/build/repository/`, no en Nexus. El ejemplo consume `io.adjoe.protections:security-android:0.1.0`.

## 2. Preparar la Mac Apple Silicon

Instalar las herramientas mediante sus fuentes oficiales y asegurarse de contar con conexión a las dependencias de Flutter, Gradle y Maven:

- [Flutter para macOS](https://docs.flutter.dev/get-started/install/macos) y [configuración para Android](https://docs.flutter.dev/platform-integration/android/setup). El proyecto observó Flutter 3.47.9 y Dart 3.13.7; el plugin exige Flutter `>=3.44.0` y Dart `^3.13.7`. Usar una versión compatible y conservar `pubspec.lock`.
- Android Studio y Android SDK: platform-tools, Android SDK Platform 36, Build-Tools 36.0.0, CMake 3.22.1 y NDK. El laboratorio utilizó NDK 28.2.13676358. Flutter también puede requerir la versión de NDK indicada por su configuración; instalar la que solicite si difiere.
- JDK 17 para ejecutar Gradle; Gradle 9.3.1 se descarga mediante el wrapper del proyecto. El SDK compila con Java 17, AGP 9.1.0 y Kotlin 2.4.0.
- Python 3, Git, Xcode Command Line Tools, `make`, Perl y OpenSSL 3 para las herramientas de construcción. En macOS el `openssl` del sistema puede ser LibreSSL; confirmar que el elegido es OpenSSL 3. Para bundletool usar además Java y [bundletool oficial](https://github.com/google/bundletool/releases), versión 1.18.3 probada en el laboratorio.

En Terminal, sustituir la primera ruta si el checkout está en otra ubicación:

```sh
cd /Users/kenny/Projects/FlutterProjects/security-concepts-mobile
export ADJOE_ROOT="$PWD"
export ANDROID_HOME="$HOME/Library/Android/sdk"
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/28.2.13676358"
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
# Si OpenSSL 3 se instaló con Homebrew en Apple Silicon:
export PATH="/opt/homebrew/opt/openssl@3/bin:$PATH"

uname -m
flutter --version
flutter doctor -v
java -version
python3 --version
openssl version
adb version
ls "$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/darwin-x86_64/bin"
```

`uname -m` normalmente muestra `arm64` en M1. La ruta `darwin-x86_64` es la esperada por `build_android_openssl.sh` aunque la Mac sea Apple Silicon; no cambiarla solo por el nombre. Si la herramienta del NDK no ejecuta, revisar el NDK instalado y la compatibilidad de sus binarios en esa Mac; Rosetta puede ser necesaria para herramientas Intel. No asumir que cambiar el nombre de la carpeta corrige el problema.

Si están instaladas las Android SDK Command-line Tools, un ejemplo de instalación de componentes es:

```sh
sdkmanager --sdk_root="$ANDROID_HOME" \
  'platform-tools' 'platforms;android-36' 'build-tools;36.0.0' \
  'cmake;3.22.1' 'ndk;28.2.13676358'
flutter doctor --android-licenses
```

Comprobar y aceptar las licencias cuando corresponda. `flutter doctor -v` muestra el Java y Android SDK realmente usados por Flutter; mantenerlos coherentes con la terminal. La ruta de Flutter debe ser escribible para su usuario, pues Flutter actualiza su caché. `requirements-flutter.txt` es un inventario histórico, **no** se instala con `pip`.

## 3. Definir directorios de laboratorio

En cada terminal nueva volver a definir las variables. Estas rutas son ejemplos locales; no poner secretos dentro del repositorio. `EVIDENCE` debe ser un directorio nuevo y vacío:

```sh
cd "$ADJOE_ROOT"
export ADJOE_LAB="$HOME/adjoe-lab"
export ADJOE_OPENSSL="$ADJOE_LAB/openssl-android-3.5.10"
export ADJOE_POLICY="$ADJOE_LAB/policy/security-policy.json"
export ADJOE_EVIDENCE="$ADJOE_LAB/evidence/build-001"
export ADJOE_APK="$ADJOE_ROOT/packages/adjoe_protections/example/build/app/outputs/flutter-apk/app-release.apk"
export ADJOE_AAB="$ADJOE_ROOT/packages/adjoe_protections/example/build/app/outputs/bundle/release/app-release.aab"
export ADJOE_MANIFEST="$ADJOE_ROOT/tools/build/manifests/adjoe-integrity-reference-v1.json"
export ADJOE_PACKAGE="com.example.adjoe_protections_example"
mkdir -p "$ADJOE_LAB" "$ADJOE_LAB/policy"
```

Para otra ejecución elegir otro nombre, por ejemplo `build-002`. El pipeline hace `flutter clean`, recompila el ejemplo y reemplaza la publicación Maven local; no ejecutarlo concurrentemente en el mismo checkout ni borrar evidencia anterior.

## 4. Compilar OpenSSL para las dos ABI

El script espera exactamente el tarball OpenSSL 3.5.10 cuyo SHA-256 está fijado en el propio script. Obtenerlo de la [distribución oficial de OpenSSL](https://github.com/openssl/openssl/releases/tag/openssl-3.5.10), comprobar la procedencia y su digest oficial y guardarlo en la ruta indicada. No usar el binario OpenSSL de macOS como biblioteca Android.

```sh
export ADJOE_OPENSSL_ARCHIVE="$ADJOE_LAB/openssl-3.5.10.tar.gz"
shasum -a 256 "$ADJOE_OPENSSL_ARCHIVE"
# El hash esperado por el script es:
# 809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03
sh tools/build/build_android_openssl.sh "$ADJOE_OPENSSL_ARCHIVE" "$ADJOE_OPENSSL"
ls "$ADJOE_OPENSSL/armeabi-v7a/lib/libssl.a" "$ADJOE_OPENSSL/arm64-v8a/lib/libssl.a"
ls "$ADJOE_OPENSSL/armeabi-v7a/lib/libcrypto.a" "$ADJOE_OPENSSL/arm64-v8a/lib/libcrypto.a"
```

El script comprueba el digest, compila con Android API 29 e instala cabeceras y bibliotecas estáticas separadas. No descarga archivos. Si se actualiza OpenSSL, hace falta revisar y actualizar explícitamente la versión y el hash fijados en el script.

## 5. Preparar la política de compilación

Para un build reproducible se necesita un JSON válido con alias, hostname DNS, certificados CA públicos PEM y dos o más pins SPKI distintos. Para probar el arranque y la actualización remota se necesita además un endpoint real de laboratorio, la clave pública Ed25519 y una política remota correctamente firmada y vigente. La clave privada de la CA o de firma nunca se incorpora al JSON ni al proyecto.

El esquema siguiente es una **plantilla**, no una configuración operativa; reemplazar host, certificados y pins por los del entorno controlado. Cada archivo CA contiene exactamente un certificado PEM con `CA:TRUE`; rutas relativas se resuelven desde el JSON. Cada pin tiene formato `sha256/` seguido de base64 de 32 bytes, y deben ser distintos. El alias debe seguir siendo `PAYMENTS_API` para el ejemplo actual.

```json
{
  "schemaVersion": 1,
  "domains": [{
    "alias": "PAYMENTS_API",
    "host": "api.example.com",
    "caCertificates": ["ca-publica.pem"],
    "pins": [
      "sha256/AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=",
      "sha256/AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI="
    ]
  }],
  "update": {
    "endpointAlias": "PAYMENTS_API",
    "path": "/security/pins",
    "signingPublicKey": "update-public.pem"
  }
}
```

Opcionalmente, añadir al nivel superior `"startupGate": {"onNetworkError": "CLOSE_APP"}` (valor por defecto) o `"NOTIFY_APP"` para que, sin red en el arranque, la app reciba `action: NOTIFY_APP` y muestre su propio aviso en vez de cerrarse; los errores de pin, CA o política siempre cierran. Los pins del ejemplo son ficticios, no un respaldo válido. Guardar el JSON como `$ADJOE_POLICY`, colocar a su lado `ca-publica.pem` y `update-public.pem` reales, y validar antes del build:

```sh
python3 tools/build/generate_embedded_ca.py "$ADJOE_POLICY" \
  --output "$ADJOE_LAB/policy/check-policy.h"
```

El campo `update` es opcional para generar el SDK, pero la UI del ejemplo ejecuta `enforceStartupPinning('PAYMENTS_API')` al arrancar: si actualización o TLS fallan puede cerrar la tarea y no permitirá usar los botones. Para observar el flujo completo preparar un endpoint funcional y firmado; un manifiesto sintácticamente válido por sí solo no basta. Consultar [política y actualización](pinning-nativo-y-actualizacion.md) y [escenarios remotos](pruebas-actualizacion-remota.md).

## 6. Construir AAR, APK y AAB para ARMv7 y ARM64

Preparar primero el ejemplo Flutter; esto genera la configuración local de Flutter/Android necesaria para Gradle:

```sh
cd "$ADJOE_ROOT/packages/adjoe_protections/example"
flutter pub get
cd "$ADJOE_ROOT"
python3 tools/build/build_adjoe_example.py \
  --policy "$ADJOE_POLICY" \
  --openssl-dir "$ADJOE_OPENSSL" \
  --output-dir "$ADJOE_EVIDENCE" \
  --app-id "$ADJOE_PACKAGE" \
  --enable-armv7 --check-aab
```

El script crea una primera versión provisional, genera referencias de ambas ABI desde el APK, recompila y comprueba que las referencias coincidan con el artefacto final. Puede necesitar hasta tres intentos. Con `--check-aab` también genera y revisa el AAB. `--app-id` etiqueta la evidencia; **no cambia ni valida** el `applicationId`.

Resultados principales:

```text
$ADJOE_EVIDENCE/security-android.aar
$ADJOE_EVIDENCE/build-record.json
$ADJOE_EVIDENCE/references/generated/release/f06_reference.h ... f08_reference.h
$ADJOE_EVIDENCE/references-armv7/generated/release/f06_reference.h ... f08_reference.h
$ADJOE_APK
$ADJOE_AAB
```

Comprobar los hashes y conservar esos archivos junto con la política y versiones de herramientas:

```sh
cat "$ADJOE_EVIDENCE/build-record.json"
shasum -a 256 "$ADJOE_EVIDENCE/security-android.aar" "$ADJOE_APK" "$ADJOE_AAB"
```

El AAR es release; el ejemplo usa **firma debug incluso en release**. Esa configuración sirve para laboratorio y no para publicar. Una compilación posterior puede reemplazar el APK/AAB en `build/`; conservar copias y cotejarlas con el `build-record.json` de la misma ejecución.

## 7. Verificar las arquitecturas sin dispositivo

Utilizar siempre el APK/AAB y las referencias exactas de un mismo build:

```sh
python3 tools/build/verify_adjoe_apk.py "$ADJOE_APK" \
  --variant release --manifest "$ADJOE_MANIFEST" \
  --reference-dir "$ADJOE_EVIDENCE/references/generated/release"

python3 tools/build/verify_armv7_references.py "$ADJOE_APK" \
  --variant release \
  --reference-dir "$ADJOE_EVIDENCE/references-armv7/generated/release"

python3 tools/build/verify_adjoe_aab.py "$ADJOE_AAB" \
  --variant release --manifest "$ADJOE_MANIFEST" \
  --reference-dir "$ADJOE_EVIDENCE/references/generated/release" \
  --armv7-reference-dir "$ADJOE_EVIDENCE/references-armv7/generated/release"
```

ARMv7 debe indicar `OK` y coincidencia de headers y digest; el AAB debe superar ambas verificaciones. Estos scripts cotejan ELF empaquetados y presencia del digest en el verificador; **no demuestran** que cada referencia esté incorporada, que la app funcione en Android ni que el AAB tenga la firma correcta.

Para producir y cotejar APK separados por ABI a partir del mismo AAR publicado:

```sh
cd "$ADJOE_ROOT/packages/adjoe_protections/example"
flutter build apk --release --split-per-abi --target-platform android-arm,android-arm64 --no-pub
cd "$ADJOE_ROOT"
python3 tools/build/verify_adjoe_splits.py \
  packages/adjoe_protections/example/build/app/outputs/flutter-apk/app-armeabi-v7a-release.apk \
  packages/adjoe_protections/example/build/app/outputs/flutter-apk/app-arm64-v8a-release.apk \
  --variant release --manifest "$ADJOE_MANIFEST" \
  --reference-dir "$ADJOE_EVIDENCE/references/generated/release" \
  --armv7-reference-dir "$ADJOE_EVIDENCE/references-armv7/generated/release"
```

Si un ELF cambió al recompilar, la comprobación debe fallar: no mezclar referencias; volver al flujo de build y guardar artefactos y referencias que coincidan. Este verificador de splits no comprueba firma, paquete ni conjunto completo. `--allow-unavailable-armv7` permite solo una cobertura parcial explícita y no equivale a verificar ARMv7.

## 8. Ejecutar en Android: ARMv7 y ARM64

Conectar el teléfono por USB y habilitar depuración USB o arrancar un AVD compatible. En Apple Silicon un emulador ARM64 no garantiza que Android admita apps de 32 bits: comprobar la capacidad del sistema y el resultado real de la instalación.

```sh
adb devices -l
# Si hay más de un dispositivo, indicar el serial mostrado por adb:
export ANDROID_SERIAL="SERIAL_DEL_DISPOSITIVO"
adb -s "$ANDROID_SERIAL" shell getprop ro.product.model
adb -s "$ANDROID_SERIAL" shell getprop ro.build.version.release
adb -s "$ANDROID_SERIAL" shell getprop ro.product.cpu.abilist
adb -s "$ANDROID_SERIAL" shell getprop ro.product.cpu.abilist32
```

Para ARMv7, instalar el APK universal conservado del paso 6 con la ABI explícita:

```sh
adb -s "$ANDROID_SERIAL" install --abi armeabi-v7a "$ADJOE_APK"
adb -s "$ANDROID_SERIAL" shell dumpsys package "$ADJOE_PACKAGE" | grep -E 'primaryCpuAbi|versionCode'
```

Debe figurar `primaryCpuAbi=armeabi-v7a`. Para ARM64 repetir en una instalación compatible con `--abi arm64-v8a` y confirmar `primaryCpuAbi=arm64-v8a`. Un dispositivo que anuncie ARM64 no necesariamente admite procesos de 32 bits. Si hay una instalación previa con otra firma, versión o ABI, Android puede rechazarla: revisar la causa y los datos antes de desinstalar o limpiar; no borrar datos de una app real sin autorización.

Abrir la app. Si supera el gate de red, usar **Verificar integridad** y registrar por separado función, segmentos, GOT, estado agregado y duración; usar **Recoger señales** para observar resultados y errores. `MATCH` describe solo las regiones cubiertas en ese momento. El A16 ya produjo tres `MATCH` en ARMv7, pero falta probar alteración/restauración, reinicio, otros equipos y Android 10. Si se cierra al iniciar, investigar conectividad, política, firma de actualización, CA, hostname y pins; no registrar contraseñas ni claves privadas.

Para TLS, el test `packages/adjoe_protections/example/integration_test/native_tls_test.dart` espera parámetros `LAB_CA_BASE64`, `LAB_TLS_HOST`, `LAB_TLS_PIN`, y opcionalmente `LAB_TLS_IP` y `LAB_OTHER_CA_BASE64`, mediante `--dart-define-from-file`. También necesita una CA compilada y un AAR coherentes con el servidor. Un `flutter test` puede recompilar e instalar otra variante: verificar después `primaryCpuAbi` y qué AAR se usó antes de atribuir el resultado a ARMv7. Ver [matriz ARMv7](pruebas-armv7.md) y [actualización remota](pruebas-actualizacion-remota.md).

## 9. Simular localmente la selección de Google Play para ARM64

Esta sección **no sube nada a Play**. `verify_adjoe_delivery.py` genera temporalmente un `.apks` desde el AAB, usa bundletool para elegir APK de un perfil y valida paquete, versión, firmante y bibliotecas ARM64. Todavía no acepta referencias ARMv7 en ese flujo y requiere cobertura parcial explícita cuando el AAB contiene ARMv7. Un perfil que seleccione exclusivamente ARMv7 falla.

Descargar bundletool 1.18.3 desde la [publicación oficial](https://github.com/google/bundletool/releases/tag/1.18.3), verificar su procedencia y guardar el JAR en `$ADJOE_LAB`. Obtener el perfil del Android conectado:

```sh
export ADJOE_BUNDLETOOL="$ADJOE_LAB/bundletool-all-1.18.3.jar"
export ADJOE_BUILD_TOOLS="$ANDROID_HOME/build-tools/36.0.0"
export ADJOE_DEVICE_SPEC="$ADJOE_LAB/device-arm64.json"
export ADJOE_DELIVERY_REPORT="$ADJOE_LAB/delivery-arm64-001.json"
java -jar "$ADJOE_BUNDLETOOL" get-device-spec \
  --device-id="$ANDROID_SERIAL" --output="$ADJOE_DEVICE_SPEC"
cat "$ADJOE_DEVICE_SPEC"
```

Para la firma debug local, obtener de forma independiente la huella del certificado configurado en el keystore de laboratorio (la contraseña estándar de este keystore debug es `android`):

```sh
keytool -list -v -keystore "$HOME/.android/debug.keystore" \
  -alias androiddebugkey -storepass android | grep -i SHA256
```

Si no existe ese keystore, generarlo mediante el entorno Android/una compilación debug antes de continuar. Copiar la huella SHA-256 observada, quitar los dos puntos y sustituir el valor siguiente. `versionCode` del ejemplo actual es `1`; comprobarlo si cambió `pubspec.yaml`.

```sh
export ADJOE_DEBUG_SIGNER="PEGAR_64_HEX_SIN_DOS_PUNTOS"
python3 tools/build/verify_adjoe_delivery.py \
  --aab "$ADJOE_AAB" --device-spec "$ADJOE_DEVICE_SPEC" \
  --bundletool-jar "$ADJOE_BUNDLETOOL" \
  --aapt2 "$ADJOE_BUILD_TOOLS/aapt2" --aapt "$ADJOE_BUILD_TOOLS/aapt" \
  --apksigner "$ADJOE_BUILD_TOOLS/apksigner" \
  --package "$ADJOE_PACKAGE" --version-code 1 --signer-sha256 "$ADJOE_DEBUG_SIGNER" \
  --variant release --manifest "$ADJOE_MANIFEST" \
  --reference-dir "$ADJOE_EVIDENCE/references/generated/release" \
  --allow-unavailable-armv7 --debug-signing --report "$ADJOE_DELIVERY_REPORT"
cat "$ADJOE_DELIVERY_REPORT"
```

El reporte se escribe solo si todos los perfiles seleccionados pasan y su ruta no existe ya. Puede repetirse `--device-spec` con otros perfiles ARM64. La opción parcial de ARMv7 en este comando refleja una limitación del flujo de entrega, aunque el AAB ya se haya cotejado por ARMv7 en el paso 7. No valida firma del AAB ni APK descargados de Play. Para otro keystore, consultar `python3 tools/build/verify_adjoe_delivery.py --help`; las contraseñas se pasan mediante archivos, no como texto en argumentos.

## 10. Comprobar la distribución real de Google Play

Requiere una app propia/autorizada en Play Console, un `applicationId` único, credenciales de publicación y configuración release apropiada. El ejemplo usa `com.example...`, firma debug e `integration_test` en release: **no es un artefacto listo para subir**. Preparar una variante de prueba y la firma de subida según el proceso del equipo, conservando referencias de su build final. Los scripts de este repositorio están ligados al ejemplo y su manifiesto: para otra app/variante hay que adaptar y verificar el flujo, no reutilizar referencias de otro ELF.

1. Verificar el AAB final por ABI con las referencias de ese mismo build, registrar SHA-256, paquete y `versionCode`. Firmar con la clave de subida correspondiente y verificar esa firma con las herramientas de Android/JDK. Nunca adjuntar claves privadas a la evidencia.
2. En Play Console consultar la huella SHA-256 del **certificado de firma de la aplicación** correspondiente al dispositivo. La firma de subida del AAB puede diferir de la firma de los APK entregados por Play. Tener en cuenta rotaciones; el verificador actual espera un único firmante configurado.
3. Publicar manualmente en una pista interna autorizada, instalar desde Play y registrar modelo, versión Android, versión de la app y ABI efectiva. Esto es una acción de publicación distinta a las pruebas locales.
4. Obtener los APK realmente instalados o los entregados para el perfil mediante las opciones disponibles de Play Console; conservar todos los splits requeridos. `adb -s "$ANDROID_SERIAL" shell pm path "$ADJOE_PACKAGE"` solo lista rutas; recuperar copias depende de los permisos. No sustituirlos por archivos generados localmente para afirmar que son los de Play.
5. Para un conjunto ARM64, ejecutar el verificador con las rutas reales, el paquete y la versión reales, y la huella de Play obtenida independientemente:

```sh
export ADJOE_PLAY_SIGNER="PEGAR_HUELLA_PLAY_64_HEX_SIN_DOS_PUNTOS"
python3 tools/build/verify_adjoe_install_set.py \
  /ruta/apks-play/base.apk /ruta/apks-play/split_config.arm64_v8a.apk \
  --aapt "$ADJOE_BUILD_TOOLS/aapt" --apksigner "$ADJOE_BUILD_TOOLS/apksigner" \
  --package "$ADJOE_PACKAGE" --version-code 1 --signer-sha256 "$ADJOE_PLAY_SIGNER" \
  --variant release --manifest "$ADJOE_MANIFEST" \
  --reference-dir "$ADJOE_EVIDENCE/references/generated/release" \
  --required-split config.arm64_v8a
```

Añadir todos los APK y `--required-split` necesarios del conjunto real; los nombres indicados son ejemplos. El script comprueba identidad, firmante, base, splits requeridos explícitamente y bibliotecas ARM64; no determina automáticamente todos los splits necesarios ni cubre rotaciones con múltiples firmantes. Para ARMv7 se puede cotejar un APK que contenga ambas bibliotecas con `verify_adjoe_splits.py` y referencias ARMv7, pero **el flujo que valida identidad y conjunto instalado todavía no cubre ARMv7**. Registrar esa ausencia como pendiente, no como prueba aprobada de Play.

6. Ejecutar integridad y pinning en la app instalada desde Play, registrar los resultados y repetir por ABI, Android, perfil y firma aplicables. La selección que hace bundletool localmente no garantiza que Play haya servido los mismos archivos. Detalle y limitaciones adicionales en [prueba Google Play](prueba-google-play.md).

## 11. Problemas frecuentes

| Síntoma | Qué revisar |
| --- | --- |
| `flutter.sdk not set in local.properties` | Ejecutar `flutter pub get` en el ejemplo y revisar `flutter doctor -v` y `example/android/local.properties`. |
| `OpenSSL archive digest mismatch` | Archivo o versión incorrectos; el script requiere el SHA-256 fijado y no descarga fuentes. |
| `OpenSSL is missing for ...` | `$ADJOE_OPENSSL` debe contener `include/openssl/ssl.h`, `lib/libssl.a` y `lib/libcrypto.a` en cada ABI. |
| `UNAVAILABLE` en integridad ARMv7 | Confirmar que se construyó con `--enable-armv7`, se instaló ese APK y se usan referencias de ese build. |
| `f06_reference.h ... does not match` | APK y referencias de builds distintos, variante incorrecta o ELF modificado; reconstruir/cotejar el conjunto correcto. |
| La app se cierra al abrir | El gate de pinning puede fallar por red, actualización o política; revisar el endpoint y configuración de laboratorio. |
| Fallo al instalar con `--abi armeabi-v7a` | Confirmar que el dispositivo admite ejecución de 32 bits y revisar incompatibilidades con una instalación previa. |
| El verificador de entrega falla para perfil ARMv7 | La verificación de conjuntos de entrega todavía es ARM64; usar el cotejo estático ARMv7 y registrar lo pendiente. |

No hay publicación automática en Nexus, Play ni CI en estos pasos. Guardar el reporte, hashes, versiones, referencias, política pública, versión del dispositivo y resultados por escenario; no guardar claves privadas, credenciales ni datos de sesión.
