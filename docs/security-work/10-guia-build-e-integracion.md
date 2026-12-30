# 10 — Guía de build e integración

Proceso completo desde el entorno hasta la distribución en Google Play. Para el pipeline automatizado ver [05](05-pipeline-y-distribucion.md); para el laboratorio ver [06](06-guia-laboratorio.md); para capacidades ver [09](09-capacidades-y-casos-de-uso.md).

### Si ya habías seguido la guía: qué repetir tras el cambio a API 24

| Sección | ¿Repetir? |
|---|---|
| 1 Entorno | No |
| 2 OpenSSL | **Sí**: el anterior era para API 29 |
| 3.1 Clave Ed25519 | **No**: generar otra invalida la política ya publicada (`SIGNATURE_INVALID`) |
| 3.2–3.3 Pins y manifiesto | No, salvo que cambien el certificado, los dominios o los pins |
| 4 Header | No a mano: `build_adjoe_example.py` lo regenera |
| 5.1 Build | **Sí**, con un `--output-dir` nuevo o vacío |
| 6 Verificación | **Sí**, con el APK y las referencias del build nuevo |
| 7–8 Integración | Refrescar la dependencia y recompilar la app |
| 11 Política remota | Solo si la política publicada no está firmada con la clave del build |

---

## 1. Entorno de desarrollo

### 1.1 Requisitos de host

| Herramienta | Versión mínima | Notas |
|---|---|---|
| macOS (Apple Silicon o Intel) | 13+ | Linux funciona con rutas equivalentes |
| Xcode CLT | Cualquiera reciente | Solo para clang host |
| Homebrew | Cualquiera | Para OpenSSL 3 y herramientas |
| JDK | 17 | Gradle 9+ exige JDK 17 |
| Android Studio / SDK | SDK 36 | Solo SDK, no IDE obligatorio |
| Android NDK | 28.2.13676358 | Versión fijada en CMakeLists |
| CMake (SDK) | 3.22.1 | Viene con el NDK |
| Flutter | ≥ 3.44.0 | Plugin exige esta versión |
| Python | ≥ 3.11 | Para todos los scripts de tools/ |
| OpenSSL 3 (host) | ≥ 3.0 | **Homebrew, no LibreSSL del sistema** |
| bundletool | 1.18.3 | Solo para verificación AAB/Google Play |

### 1.2 Instalación de dependencias de host

```sh
# Homebrew
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# OpenSSL 3 (obligatorio; el openssl de macOS es LibreSSL y rompe los generadores)
brew install openssl@3

# Python deps
pip3 install cryptography pyOpenSSL

# bundletool
brew install bundletool
# o manualmente:
curl -L -o ~/bin/bundletool.jar \
  https://github.com/google/bundletool/releases/download/1.18.3/bundletool-all-1.18.3.jar
```

### 1.3 Variables de entorno (añadir a `~/.zshrc` o `~/.bashrc`)

```sh
export ADJOE_ROOT="$HOME/Projects/FlutterProjects/security-concepts-mobile"
export ANDROID_HOME="$HOME/Library/Android/sdk"
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/28.2.13676358"
export JAVA_HOME=/Library/Java/JavaVirtualMachines/jdk-17.jdk/Contents/Home
export PATH="$JAVA_HOME/bin:/opt/homebrew/opt/openssl@3/bin:$ANDROID_HOME/platform-tools:$PATH"
```

Verificar:

```sh
java -version          # openjdk 17...
openssl version        # OpenSSL 3.x.x  (NO LibreSSL)
flutter doctor -v      # mismo JDK y SDK detectados
adb devices            # dispositivo o emulador
```

---

## 2. Compilar OpenSSL para Android

El SDK embebe OpenSSL 3 dentro de `libadjoe_protection.so`. Debe compilarse para las dos ABI objetivo antes de compilar el AAR.

```sh
mkdir -p ~/adjoe-lab

# Descargar fuente con SHA-256 fijado
curl -sSL -o ~/adjoe-lab/openssl-3.5.10.tar.gz \
  https://github.com/openssl/openssl/releases/download/openssl-3.5.10/openssl-3.5.10.tar.gz

# Verificar integridad (el script la verifica internamente, pero se puede comprobar antes)
shasum -a 256 ~/adjoe-lab/openssl-3.5.10.tar.gz
# esperado: 809c7302...ca03

# Compilar para arm64-v8a y armeabi-v7a
sh "$ADJOE_ROOT/tools/build/build_android_openssl.sh" \
  ~/adjoe-lab/openssl-3.5.10.tar.gz \
  ~/adjoe-lab/openssl-android-3.5.10-api24 \
  24
```

El tercer argumento es la API de Android (24 por defecto) y debe ser igual o menor que el `minSdk` de `compat.versions.toml` (sección 5.0). Queda anotada en `android-api.txt`; el orquestador rechaza un OpenSSL compilado para una API superior y avisa si falta ese archivo. **Un OpenSSL compilado antes de este cambio usaba API 29 y debe regenerarse.**

Salida esperada:

```
[arm64-v8a] Configuring OpenSSL 3.5.10...
[arm64-v8a] Building...
[arm64-v8a] Done → ~/adjoe-lab/openssl-android-3.5.10-api24/arm64-v8a/
[armeabi-v7a] Configuring OpenSSL 3.5.10...
[armeabi-v7a] Building...
[armeabi-v7a] Done → ~/adjoe-lab/openssl-android-3.5.10-api24/armeabi-v7a/
```

Tarda entre 5 y 15 minutos según el host. Los artefactos son estáticos (`libssl.a`, `libcrypto.a`) y no se suben al repositorio.

---

## 3. Crear el manifiesto de build (política de seguridad)

El manifiesto define los dominios que el SDK protege, sus CA raíz, los pins SPKI SHA-256 de bootstrap y el endpoint de política remota. Este archivo **nunca se sube al repositorio** si contiene rutas a claves privadas.

### 3.1 Generar la clave Ed25519

> **Solo la primera vez.** Repetir este paso sobrescribe la clave. Los builds nuevos rechazarán la política publicada hasta firmarla de nuevo (sección 11) y los builds ya distribuidos rechazarán las políticas firmadas con la clave nueva.

```sh
mkdir -p ~/adjoe-lab/private && chmod 700 ~/adjoe-lab/private

# Generar clave privada (nunca al repositorio)
openssl genpkey -algorithm ed25519 \
  -out ~/adjoe-lab/private/update-ed25519-private.pem
chmod 600 ~/adjoe-lab/private/update-ed25519-private.pem

# Extraer clave pública (esta sí puede ir al manifiesto de build)
openssl pkey -in ~/adjoe-lab/private/update-ed25519-private.pem \
  -pubout -out ~/adjoe-lab/policy/keys/update-ed25519-public.pem
```

### 3.2 Calcular el pin SPKI del certificado del servidor

```sh
# Obtener el pin del certificado hoja del endpoint
openssl s_client -connect beex-mobile-security.abexa.pe:443 \
  -servername beex-mobile-security.abexa.pe </dev/null 2>/dev/null \
  | openssl x509 -pubkey -noout \
  | openssl pkey -pubin -outform der \
  | openssl dgst -sha256 -binary \
  | base64
# ejemplo de salida: TkYTqEOabdZvHC7kvVHvHLoQ77TTLNzWUb7BWF2vulk=
```

### 3.3 Estructura del manifiesto

```json
{
  "schemaVersion": 1,
  "domains": [
    {
      "alias": "PAYMENTS_API",
      "host": "api.miaplicacion.com",
      "caCertificates": ["policy/certs/ca-raiz.pem"],
      "pins": [
        "sha256/TkYTqEOabdZvHC7kvVHvHLoQ77TTLNzWUb7BWF2vulk=",
        "sha256/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
      ]
    },
    {
      "alias": "SECURITY_UPDATE",
      "host": "security.miaplicacion.com",
      "caCertificates": ["policy/certs/ca-raiz.pem"],
      "pins": [
        "sha256/TkYTqEOabdZvHC7kvVHvHLoQ77TTLNzWUb7BWF2vulk=",
        "sha256/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
      ]
    }
  ],
  "update": {
    "endpointAlias": "SECURITY_UPDATE",
    "path": "/security/pins",
    "signingPublicKey": "policy/keys/update-ed25519-public.pem"
  },
  "startupGate": {
    "onNetworkError": "NOTIFY_APP"
  }
}
```

Reglas del manifiesto:
- `alias`: `[A-Z][A-Z0-9_]{1,31}`, estable entre builds.
- `pins`: mínimo 2, máximo 8 por dominio. El segundo pin es de respaldo; **reemplazarlo antes de producción**.
- `startupGate.onNetworkError`: `CLOSE_APP` (por defecto) o `NOTIFY_APP`. Solo afecta errores de red; fallos de pin, CA o hostname siempre cierran. **No viaja en la política remota.**
- `caCertificates`: PEM con `CA:TRUE`. Las rutas son relativas al directorio donde se invoca `generate_embedded_ca.py`.

Ver ejemplo completo en [`tools/build/manifests/beex-security-manifest.example.json`](../../tools/build/manifests/beex-security-manifest.example.json).

---

## 4. Generar el header de política embebida

`generate_embedded_ca.py` valida el manifiesto y produce `embedded_policy.h`, que se compila dentro de `libadjoe_protection.so`. Debe regenerarse cuando cambien CA, pins de bootstrap, endpoint, alias, clave pública o `startupGate`.

```sh
python3 "$ADJOE_ROOT/tools/build/generate_embedded_ca.py" \
  ~/adjoe-lab/policy/security-policy.json \
  --output ~/adjoe-lab/policy/embedded_policy.h
```

Salida esperada:

```
[OK] Schema version 1
[OK] Domain PAYMENTS_API: host=api.miaplicacion.com, 1 CA(s), 2 pin(s)
[OK] Domain SECURITY_UPDATE: host=security.miaplicacion.com, 1 CA(s), 2 pin(s)
[OK] Update endpoint: SECURITY_UPDATE /security/pins
[OK] Signing public key: Ed25519, 32 bytes
[OK] startupGate.onNetworkError: NOTIFY_APP → kStartupNetworkErrorAction = 1
Written: ~/adjoe-lab/policy/embedded_policy.h
```

Verificar que el header contiene:

```sh
grep kStartupNetworkErrorAction ~/adjoe-lab/policy/embedded_policy.h
# static constexpr int kStartupNetworkErrorAction = 1;  (1=NOTIFY_APP, 0=CLOSE_APP)
```

---

## 5. Compilar el AAR (dos pasadas)

El SDK requiere dos pasadas porque `libadjoe_integrity.so` contiene SHA-256 de regiones del ELF de `libadjoe_protection.so`. El ELF de protección debe existir antes de generar las referencias; las referencias deben existir antes de compilar el verificador.

### 5.0 Compatibilidad con las apps consumidoras

Los niveles del AAR se configuran en [`packages/adjoe_security_android/compat.versions.toml`](../../packages/adjoe_security_android/compat.versions.toml). Un único AAR sirve para todas las apps que estén en esos niveles **o por encima**: usar el valor más bajo de todos los targets, no un AAR por app.

| Clave | Valor | Efecto en el consumidor |
|---|---|---|
| `minSdk` | 24 | `minSdk` más bajo admitido (el código no soporta menos de 24) |
| `consumerMinCompileSdk` | 31 | `compileSdk` más bajo admitido |
| `jvmTarget` | 1.8 | Bytecode legible con JDK 8, 11 o 17 |
| `kotlinMetadata` | 1.6.0 | Apps Kotlin 1.5 o superior |
| `kotlinStdlib` | 1.6.21 | Versión mínima de `kotlin-stdlib` que se pide |
| `compileSdk`, `kotlinLanguage` | 36, 1.8 | Solo afectan a la compilación del SDK |

El `targetSdk` lo decide siempre la app. AGP 9.1, Gradle 9.3.1 y JDK 17 solo hacen falta para **compilar** el SDK, no para consumirlo.

Para usar otro archivo: `--compat ruta.toml` en `build_adjoe_example.py`, o `-PadjoeCompat=/ruta/absoluta.toml` en Gradle. Los niveles usados quedan en `build-record.json`.

### 5.1 Build completo automatizado

```sh
mkdir -p ~/adjoe-lab/evidence/build-001

# Genera gradlew si no existe
(cd "$ADJOE_ROOT/packages/adjoe_protections/example" && \
  flutter pub get && flutter build apk --config-only)

# Build de dos pasadas + verificación
python3 "$ADJOE_ROOT/tools/build/build_adjoe_example.py" \
  --policy ~/adjoe-lab/policy/security-policy.json \
  --openssl-dir ~/adjoe-lab/openssl-android-3.5.10-api24 \
  --output-dir ~/adjoe-lab/evidence/build-001 \
  --app-id com.miaplicacion.app \
  --enable-armv7 \
  --check-aab

# Copiar el APK a la evidencia
cp "$ADJOE_ROOT/packages/adjoe_protections/example/build/app/outputs/flutter-apk/app-release.apk" \
   ~/adjoe-lab/evidence/build-001/
```

Parámetros relevantes:

| Parámetro | Descripción |
|---|---|
| `--policy` | Manifiesto de build (genera el header) |
| `--openssl-dir` | Directorio con `arm64-v8a/` y `armeabi-v7a/` de OpenSSL |
| `--output-dir` | Destino de evidencia (AAR, referencias, `build-record.json`) |
| `--app-id` | Etiqueta en `build-record.json` (no afecta el APK) |
| `--enable-armv7` | Incluye ARMv7 con integridad; sin él el stub devuelve `UNAVAILABLE` |
| `--compat` | Archivo TOML de compatibilidad (por defecto `compat.versions.toml`) |
| `--check-aab` | Verifica también el AAB generado |
| `--allow-unavailable-armv7` | Acepta cobertura parcial ARMv7 sin error |

`--output-dir` debe estar vacío: usar un nombre nuevo (`build-002`, …) en cada build y el mismo en la sección 6.

Tiempo aproximado: 6–10 minutos en Apple Silicon M1/M2.

Salida esperada en `~/adjoe-lab/evidence/build-001/`:

```
build-record.json              # versiones, hashes, timestamps
embedded_policy.h              # header compilado
references/                    # referencias ARM64 (F06/F07/F08)
  generated/release/
    adjoe-integrity-manifest.json
    f06_function_reference.bin
    f07_segment_*.bin
    f08_got_reference.bin
references-armv7/              # referencias ARMv7
  generated/release/
    ...
app-release.apk                # (copiado manualmente)
```

### 5.2 Build manual (sin orquestador)

Para entender las pasadas o depurar:

```sh
POLICY=~/adjoe-lab/policy/security-policy.json
OPENSSL=~/adjoe-lab/openssl-android-3.5.10-api24
OUT=~/adjoe-lab/evidence/build-001
GRADLE="$ADJOE_ROOT/packages/adjoe_protections/example/android/gradlew \
  -p $ADJOE_ROOT/packages/adjoe_security_android"

# Pasada 1: compilar libadjoe_protection con el header; sin referencias de integridad todavía
$GRADLE -PadjoeOpenSslDir=$OPENSSL -PadjoeCaHeader=$OUT/embedded_policy.h \
  assembleRelease

# Extraer el ELF arm64-v8a del AAR de pasada 1
unzip -p $ADJOE_ROOT/packages/adjoe_security_android/build/outputs/aar/security-android-release.aar \
  jni/arm64-v8a/libadjoe_protection.so > /tmp/libadjoe_protection_pass1.so

# Generar referencias ARM64
python3 "$ADJOE_ROOT/tools/build/generate_integrity_references.py" \
  /tmp/libadjoe_protection_pass1.so \
  --output-dir $OUT/references/generated/release

# (Opcional) Generar referencias ARMv7
python3 "$ADJOE_ROOT/tools/build/generate_armv7_references.py" \
  /tmp/libadjoe_protection_armeabi-v7a_pass1.so \
  --output-dir $OUT/references-armv7/generated/release

# Pasada 2: compilar con referencias; el ELF final debe coincidir con el de pasada 1
$GRADLE -PadjoeOpenSslDir=$OPENSSL -PadjoeCaHeader=$OUT/embedded_policy.h \
  -PadjoeIntegrityReferenceDir=$OUT/references \
  -PadjoeArmv7IntegrityReferenceDir=$OUT/references-armv7 \
  publishReleasePublicationToLocalSdkRepository
```

---

## 6. Verificar el artefacto

Siempre verificar con el APK/AAB y las referencias **del mismo build**. Un APK diferente invalidará todas las comparaciones SHA-256.

### 6.1 APK ARM64

```sh
python3 "$ADJOE_ROOT/tools/build/verify_adjoe_apk.py" \
  ~/adjoe-lab/evidence/build-001/app-release.apk \
  --variant release \
  --manifest "$ADJOE_ROOT/tools/build/manifests/adjoe-integrity-reference-v1.json" \
  --reference-dir ~/adjoe-lab/evidence/build-001/references/generated/release
```

Salida esperada:

```
[OK] Package: com.miaplicacion.app
[OK] Signer: SHA-256 = <huella>
[OK] arm64-v8a: libadjoe_protection.so present
[OK] arm64-v8a: libadjoe_integrity.so present
[OK] F06 function_code: MATCH
[OK] F07 executable_segments: MATCH (3 segments)
[OK] F08 got_references: MATCH (clock_gettime, open)
PASS
```

### 6.2 APK ARMv7

```sh
python3 "$ADJOE_ROOT/tools/build/verify_armv7_references.py" \
  ~/adjoe-lab/evidence/build-001/app-release.apk \
  --variant release \
  --reference-dir ~/adjoe-lab/evidence/build-001/references-armv7/generated/release
```

### 6.3 AAB

Con `--check-aab`, el build genera y verifica el AAB del ejemplo en `packages/adjoe_protections/example/build/app/outputs/bundle/release/`. El script no lo copia a `evidence/build-001`, por lo que se debe verificar desde su ubicación de salida:

```sh
python3 "$ADJOE_ROOT/tools/build/verify_adjoe_aab.py" \
  "$ADJOE_ROOT/packages/adjoe_protections/example/build/app/outputs/bundle/release/app-release.aab" \
  --variant release \
  --manifest "$ADJOE_ROOT/tools/build/manifests/adjoe-integrity-reference-v1.json" \
  --reference-dir ~/adjoe-lab/evidence/build-001/references/generated/release \
  --armv7-reference-dir ~/adjoe-lab/evidence/build-001/references-armv7/generated/release
```

Si se desea conservar una copia junto con la evidencia del build:

```sh
cp "$ADJOE_ROOT/packages/adjoe_protections/example/build/app/outputs/bundle/release/app-release.aab" \
  ~/adjoe-lab/evidence/build-001/app-release.aab
```

---

## 7. Integración en app Android nativa (Java/Kotlin)

### 7.1 Publicar el AAR en Maven local

El build ya lo publica en `packages/adjoe_security_android/build/repository/`. Configurar ese directorio como repositorio Maven en la app consumidora:

```kotlin
// settings.gradle.kts (app consumidora)
dependencyResolutionManagement {
    repositories {
        maven {
            url = uri("/ruta/absoluta/security-concepts-mobile/packages/adjoe_security_android/build/repository")
        }
        google()
        mavenCentral()
    }
}
```

```kotlin
// app/build.gradle.kts
dependencies {
    implementation("io.adjoe.protections:security-android:0.1.0")
}
```

### 7.2 Inicializar el SDK

Las llamadas son síncronas y devuelven un `Map`. Ejecutarlas **fuera del hilo principal**: el gate hace red.

```kotlin
import android.app.Activity
import android.os.Bundle
import io.adjoe.protections.SecuritySdk
import java.util.concurrent.Executors

class MainActivity : Activity() {
    private val worker = Executors.newSingleThreadExecutor()
    private lateinit var sdk: SecuritySdk

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        sdk = SecuritySdk(applicationContext)
        worker.execute {
            sdk.initialize()
            val gate = sdk.enforceStartupPinning("PAYMENTS_API")
            runOnUiThread {
                when {
                    gate["status"] == "ALLOWED" -> enableApp()
                    gate["action"] == "NOTIFY_APP" -> showNetworkError()
                    // En Android nativo el SDK no cierra la app: debe hacerlo la app.
                    else -> finishAffinity()
                }
            }
        }
    }

    override fun onDestroy() {
        worker.execute { sdk.close() }
        worker.shutdown()
        super.onDestroy()
    }

    private fun enableApp() { /* continuar */ }
    private fun showNetworkError() { /* pantalla de reintento */ }
}
```

### 7.3 Recoger señales

```kotlin
/** Convierte la lista "checks" en checkId → status. */
fun statuses(result: Map<String, Any>): Map<String, String> =
    (result["checks"] as List<*>).filterIsInstance<Map<*, *>>()
        .associate { it["checkId"].toString() to it["status"].toString() }

// En el worker, después de initialize():
val signals = statuses(sdk.collectSignals())
val root = signals["ROOT_SU_PATH"]           // "DETECTED" / "CLEAR" / "UNAVAILABLE" / "ERROR"
val frida = signals["FRIDA_MODULE_MARKERS"]
val rwx = signals["WRITABLE_EXEC_MAPPINGS"]
val memfd = signals["PRIVATE_EXEC_MEMFD"]
// Enviar signals al backend para decisión de riesgo
```

### 7.4 Verificar integridad

```kotlin
val result = sdk.verifyIntegrity()
result["status"]                  // global: "MATCH" / "MISMATCH" / "ERROR" / "UNAVAILABLE"
val integrity = statuses(result)  // vacío si es "UNAVAILABLE"
integrity["FUNCTION_CODE"]        // "MATCH" / "MISMATCH" / "ERROR"
integrity["EXECUTABLE_SEGMENTS"]
integrity["GOT_REFERENCES"]
```

**Importante:** estos resultados son locales y manipulables por un atacante con root (ver E5 en [07](07-evidencias.md)). El backend debe aplicar su propio desafío de atestación.

### 7.5 Requerimientos de AndroidManifest

```xml
<!-- Permisos mínimos requeridos por el SDK -->
<uses-permission android:name="android.permission.INTERNET" />
<uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
```

---

## 8. Integración en app Flutter

### 8.1 Dependencia del plugin

El plugin `adjoe_protections` consume el AAR publicado en Maven local. El build debe ejecutarse antes de `flutter pub get`.

```yaml
# pubspec.yaml de la app consumidora
dependencies:
  flutter:
    sdk: flutter
  adjoe_protections:
    path: /ruta/security-concepts-mobile/packages/adjoe_protections
    # o, cuando esté publicado:
    # adjoe_protections: ^0.1.0
```

```kotlin
// android/build.gradle.kts de la app Flutter
allprojects {
    repositories {
        maven {
            url = uri("/ruta/security-concepts-mobile/packages/adjoe_security_android/build/repository")
        }
    }
}
```

### 8.2 Gate de arranque

```dart
import 'package:adjoe_protections/adjoe_protections.dart';

Future<void> _runStartupGate() async {
  final gate = await AdjoeProtections().enforceStartupPinning(
    alias: 'PAYMENTS_API',
  );

  if (gate['action'] == 'NOTIFY_APP') {
    // Error de red: mostrar pantalla de reintento, NO continuar
    setState(() => _showNetworkError = true);
    return;
  }

  if (gate['status'] != 'ALLOWED') {
    // El plugin ya llamó finishAffinity(); simplemente no continuar
    return;
  }

  // Continuar con la app
  _enableFeatures();
}
```

### 8.3 Recoger señales

Requiere que antes se haya llamado a `initialize()` o a `enforceStartupPinning()` en la misma instancia del plugin.

```dart
/// Convierte la lista "checks" en checkId → status.
Map<String, String> statuses(Map<String, Object?> result) => {
      for (final check in (result['checks'] as List? ?? const []).cast<Map>())
        '${check['checkId']}': '${check['status']}',
    };

final signals = statuses(await AdjoeProtections().collectSignals());

final risk = {
  'root': signals['ROOT_SU_PATH'] ?? 'UNKNOWN',
  'frida': signals['FRIDA_MODULE_MARKERS'] ?? 'UNKNOWN',
  'rwx': signals['WRITABLE_EXEC_MAPPINGS'] ?? 'UNKNOWN',
  'memfd': signals['PRIVATE_EXEC_MEMFD'] ?? 'UNKNOWN',
};
// Enviar risk al backend
```

### 8.4 Verificar integridad

```dart
final result = await AdjoeProtections().verifyIntegrity();
final overall = result['status'];     // 'MATCH' | 'MISMATCH' | 'ERROR' | 'UNAVAILABLE'
final integrity = statuses(result);   // vacío si es 'UNAVAILABLE'

final f06 = integrity['FUNCTION_CODE'];
final f07 = integrity['EXECUTABLE_SEGMENTS'];
final f08 = integrity['GOT_REFERENCES'];
```

### 8.5 Telemetría del último check de pinning

```dart
final check = await AdjoeProtections().getLastPinningCheck('PAYMENTS_API');
// check['lastStatus']      → 'OK' | 'PIN_MISMATCH' | 'NETWORK_ERROR' | ...
// check['lastAttemptAtUtc'] → timestamp UTC (reloj local, no confiable como autorización)
```

### 8.6 Requerimientos Flutter mínimos

- Flutter ≥ 3.44.0
- `minSdkVersion` ≥ 24 (Android 7.0)
- El plugin no requiere permisos adicionales a los declarados en la sección 7.5

---

## 9. Firma del APK/AAB

El ejemplo usa la firma debug de Flutter en release. Para producción:

```sh
# Generar keystore (guardar de forma segura, nunca al repositorio)
keytool -genkey -v \
  -keystore ~/adjoe-lab/private/release.keystore \
  -alias mi-app \
  -keyalg RSA -keysize 2048 -validity 10000

# Configurar en android/key.properties (fuera del repositorio)
storeFile=/ruta/release.keystore
storePassword=contraseña
keyAlias=mi-app
keyPassword=contraseña
```

```kotlin
// android/app/build.gradle.kts
val keyProperties = Properties().apply {
    load(rootProject.file("key.properties").inputStream())
}

android {
    signingConfigs {
        create("release") {
            storeFile = file(keyProperties["storeFile"] as String)
            storePassword = keyProperties["storePassword"] as String
            keyAlias = keyProperties["keyAlias"] as String
            keyPassword = keyProperties["keyPassword"] as String
        }
    }
    buildTypes {
        release { signingConfig = signingConfigs.getByName("release") }
    }
}
```

**IMPORTANTE:** `PACKAGE_IDENTITY` incluye la huella del firmante. Un APK re-firmado con clave diferente devolverá `DETECTED` en `PACKAGE_IDENTITY`, siempre que se pasen el paquete y la huella esperados a `initialize()`; sin ellos devuelve `UNAVAILABLE`. La integridad F06-F08 también detectará el `.so` modificado si el APK fue manipulado antes de re-firmarse.

---

## 10. Distribución en Google Play (AAB)

### 10.1 Construir el AAB

```sh
# El build_adjoe_example.py ya genera el AAB con --check-aab
# Para construirlo manualmente desde Flutter:
flutter build appbundle --release

# El AAB queda en:
# build/app/outputs/bundle/release/app-release.aab
```

### 10.2 Verificar el AAB antes de subir

```sh
python3 "$ADJOE_ROOT/tools/build/verify_adjoe_aab.py" \
  build/app/outputs/bundle/release/app-release.aab \
  --variant release \
  --manifest "$ADJOE_ROOT/tools/build/manifests/adjoe-integrity-reference-v1.json" \
  --reference-dir ~/adjoe-lab/evidence/build-001/references/generated/release \
  --armv7-reference-dir ~/adjoe-lab/evidence/build-001/references-armv7/generated/release
```

### 10.3 Subir a Google Play (pista interna)

1. En Play Console → **Versiones** → **Pruebas internas** → **Crear versión nueva**.
2. Subir el AAB; Play lo firma con su propio certificado (distinto de la clave de subida).
3. Anotar la huella SHA-256 del **certificado de firma de la aplicación** en Play Console → Configuración → Integridad de la app.

### 10.4 Verificar el APK entregado por Play

```sh
# Obtener ABI del dispositivo
adb shell getprop ro.product.cpu.abilist

# Perfil del dispositivo para bundletool
bundletool get-device-spec --output=/tmp/device-spec.json

# Generar el conjunto de APK desde el AAB con la firma de Play
bundletool build-apks \
  --bundle=app-release.aab \
  --output=/tmp/app-release.apks \
  --ks=~/adjoe-lab/private/release.keystore \
  --ks-key-alias=mi-app \
  --ks-pass=pass:contraseña \
  --key-pass=pass:contraseña

# Verificar los splits ARM64
python3 "$ADJOE_ROOT/tools/build/verify_adjoe_apks.py" \
  /tmp/app-release.apks \
  --variant release \
  --manifest "$ADJOE_ROOT/tools/build/manifests/adjoe-integrity-reference-v1.json" \
  --reference-dir ~/adjoe-lab/evidence/build-001/references/generated/release \
  --expected-signer <huella-SHA256-Play>

# Verificar con perfil de dispositivo específico
python3 "$ADJOE_ROOT/tools/build/verify_adjoe_device_apks.py" \
  /tmp/app-release.apks \
  --device-spec /tmp/device-spec.json \
  --reference-dir ~/adjoe-lab/evidence/build-001/references/generated/release
```

### 10.5 Instalar desde Play y validar en dispositivo

```sh
S=SERIAL; PKG=com.miaplicacion.app

# Verificar ABI efectiva instalada por Play
adb -s $S shell dumpsys package $PKG | grep primaryCpuAbi

# Verificar los APK realmente instalados
python3 "$ADJOE_ROOT/tools/build/verify_adjoe_install_set.py" \
  --device $S --package $PKG \
  --reference-dir ~/adjoe-lab/evidence/build-001/references/generated/release \
  --expected-signer <huella-SHA256-Play>
```

Registrar: modelo, versión Android, ABI efectiva, versión SDK y resultado de verificación.

### 10.6 Límites del flujo de distribución

- Google Play puede re-comprimir recursos y re-firmar el APK; los `.so` no se modifican si se suben sin comprimir (`android:extractNativeLibs="false"`).
- La verificación de bundletool no es igual a lo que entrega Play; es una aproximación.
- ARMv7 no está cubierto por `verify_adjoe_install_set.py` ni por los flujos de conjuntos de entrega (ver backlog SW-ARMv7).

---

## 11. Gestión de la política remota

### 11.1 Crear y firmar una política (producción)

```sh
python3 "$ADJOE_ROOT/tools/build/create_signed_policy.py" \
  --baseline ~/adjoe-lab/policy/security-policy.json \
  --policy ~/adjoe-lab/policy/security-policy-v2.json \
  --private-key ~/adjoe-lab/private/update-ed25519-private.pem \
  --version 2 \
  --not-before $(date -u +%s) \
  --not-after $(python3 -c "import time; print(int(time.time()) + 86400*90)") \
  --output ~/adjoe-lab/fixtures/pins-v2.json \
  --openssl "$(which openssl)"
```

Verificar que el sobre es válido:

```sh
# El archivo debe terminar en salto de línea
xxd ~/adjoe-lab/fixtures/pins-v2.json | tail -2

# Comprobar el hash del contenido
shasum -a 256 ~/adjoe-lab/fixtures/pins-v2.json
```

### 11.2 Publicar en el endpoint

```sh
# Solo el propietario del servidor puede publicar
scp ~/adjoe-lab/fixtures/pins-v2.json usuario@servidor:/data/pins/pins.json

# Verificar que el hash servido coincide
curl -s https://mi-endpoint.ejemplo.com/security/pins | shasum -a 256
```

### 11.3 Rotación de certificado del servidor

```
Paso 1: política v(N)   → pin_actual + pin_nuevo   (publicar y esperar adopción)
Paso 2: rotar cert       → servidor usa el nuevo certificado
Paso 3: política v(N+1) → pin_nuevo               (retirar el pin viejo)
```

La política del paso 6 de [03](03-pinning-y-politica-remota.md) verifica los pins recibidos contra el servidor **antes de guardar**; una política con pin incorrecto devuelve `POLICY_PINS_UNVERIFIED` y no se guarda.

### 11.4 Fixtures de laboratorio (fuera de vigencia)

```sh
# Crear payload sin firmar para pruebas
python3 "$ADJOE_ROOT/tools/build/create_lab_pin_payload.py" \
  --baseline ~/adjoe-lab/policy/security-policy.json \
  --version 99 --expired \
  --output /tmp/payload.json

# Firmar el payload
python3 "$ADJOE_ROOT/tools/build/sign_lab_update.py" \
  --payload /tmp/payload.json \
  --private-key ~/adjoe-lab/private/update-ed25519-private.pem \
  --output ~/adjoe-lab/fixtures/pins-expired.json
```

---

## 12. Checklist de publicación

| # | Acción | Verificación |
|---|---|---|
| 1 | OpenSSL 3 compilado para arm64-v8a y armeabi-v7a | `ls ~/adjoe-lab/openssl-android-3.5.10-api24/*/libssl.a` |
| 2 | Manifiesto de build con CA y pins reales (no ficticios) | `grep AAAAAAAAAA` debe dar vacío |
| 3 | Clave Ed25519 generada y pública registrada en manifiesto | `openssl pkey -in private.pem -pubout -text` |
| 4 | `embedded_policy.h` generado con `kStartupNetworkErrorAction` correcto | `grep kStartupNetworkErrorAction` |
| 5 | Build de dos pasadas completado sin error | `build-record.json` presente |
| 6 | `verify_adjoe_apk.py` / `verify_adjoe_aab.py` PASS en ARM64 | Salida `PASS` |
| 7 | `verify_armv7_references.py` PASS si `--enable-armv7` | Salida `PASS` |
| 8 | APK firmado con keystore de producción (no debug) | `apksigner verify --print-certs app.apk` |
| 9 | Política remota publicada con pin activo + respaldo | `curl endpoint | shasum` coincide |
| 10 | Test en dispositivo físico: gate `ALLOWED`, señales, integridad | Registrar en [07](07-evidencias.md) |
| 11 | Clave privada Ed25519 **fuera del repositorio** | `git status` limpio en `private/` |
| 12 | Pin ficticio de respaldo reemplazado antes de producción | Pin real calculado con `openssl` |

---

## 13. Problemas frecuentes

| Síntoma | Causa probable | Solución |
|---|---|---|
| `openssl: LibreSSL` en generate_embedded_ca.py | PATH apunta al openssl del sistema | `export PATH="/opt/homebrew/opt/openssl@3/bin:$PATH"` |
| `gradlew: command not found` | Flutter no ha generado el wrapper | `flutter build apk --config-only` en el directorio del ejemplo |
| `POLICY_NOT_STORED` en gate (primer arranque) | No hay política guardada y la descarga falló | Verificar conectividad; precargar `signed-policy.json` vía `adb push` si es laboratorio |
| `NETWORK_ERROR` en gate con VPN activa | La VPN intercepta TCP nativo antes del handshake | Desactivar VPN o añadir excepción para el host del endpoint |
| `POLICY_PINS_UNVERIFIED` al actualizar | Política recibida con pins que no coinciden con el servidor | Publicar primero la política con el pin actual antes de rotar el cert |
| F06/F07 `MISMATCH` en producción | APK modificado o re-empaquetado por tercero | Verificar huella del firmante; comprobar hash del `.so` |
| F08 `MISMATCH` | GOT modificado en memoria (hook de función libc) | Señal de instrumentación activa; revisar A5/A6/A7 |
| `UNAVAILABLE` en verifyIntegrity() | La app no llamó a `verifyIntegrity()` o build sin referencias | Llamar explícitamente; usar `--enable-armv7` si se requiere ARMv7 |
| Build falla con `ELF mismatch` en 3.ª pasada | Compilación no determinista entre pasadas | Reejecutar `build_adjoe_example.py`; si persiste, revisar flags del compilador |
