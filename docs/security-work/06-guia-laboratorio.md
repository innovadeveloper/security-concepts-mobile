# 06 — Guía de laboratorio (Mac Apple Silicon + Android)

Procedimiento para construir el ejemplo, instalarlo por ABI y ejecutar las pruebas. Diseño del pipeline en [05](05-pipeline-y-distribucion.md); resultados en [07](07-evidencias.md).

## 1. Herramientas

| Herramienta | Versión usada |
|---|---|
| Flutter / Dart | 3.47.9 / 3.13.7 (plugin exige Flutter ≥ 3.44.0) |
| JDK para Gradle | 17 (`JAVA_HOME=/Library/Java/JavaVirtualMachines/jdk-17.jdk/Contents/Home`); Gradle 9.3.1 por wrapper, AGP 9.1.0, Kotlin 2.4.0 |
| Android SDK | Platform 36, Build-Tools 36.0.0, CMake 3.22.1, NDK 28.2.13676358 |
| OpenSSL host | OpenSSL 3 de Homebrew (`/opt/homebrew/opt/openssl@3/bin`); el `openssl` de macOS es LibreSSL y rompe los generadores |
| Frida (cliente Python) | 17.31.1 para frida-server 17.x; entorno virtual con 16.1.11 para `hluda-server` 16.x |
| bundletool | 1.18.3 (solo verificación de entrega) |

```sh
export ADJOE_ROOT="$PWD"                       # raíz del repositorio
export ANDROID_HOME="$HOME/Library/Android/sdk"
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/28.2.13676358"
export JAVA_HOME=/Library/Java/JavaVirtualMachines/jdk-17.jdk/Contents/Home
export PATH="$JAVA_HOME/bin:/opt/homebrew/opt/openssl@3/bin:$ANDROID_HOME/platform-tools:$PATH"
```

`flutter doctor -v` debe mostrar el mismo JDK y SDK. La ruta `darwin-x86_64` del NDK es la esperada aunque la Mac sea Apple Silicon.

## 2. Directorio de laboratorio (fuera del repositorio)

```text
~/adjoe-lab/
  openssl-3.5.10.tar.gz            # SHA-256 809c7302…ca03 (fijado en el script)
  openssl-android-3.5.10/          # salida de build_android_openssl.sh (ambas ABI)
  policy/security-policy.json      # manifiesto de build (+ certs/, keys/update-ed25519-public.pem)
  policy/wrong-pin-policy.json     # misma política con pins incorrectos (fixtures)
  private/update-ed25519-private.pem   # clave privada de laboratorio, chmod 600; nunca al repo
  fixtures/*.json + SHA256SUMS     # sobres firmados para el endpoint
  evidence/build-NNN/              # AAR, APK, AAB, referencias, build-record.json, logs
  venv-frida16/                    # cliente Frida 16.1.11
```

Si no existe (otra Mac), reconstruirlo:

```sh
mkdir -p ~/adjoe-lab/policy/certs ~/adjoe-lab/policy/keys ~/adjoe-lab/private && chmod 700 ~/adjoe-lab/private
curl -sSL -o ~/adjoe-lab/openssl-3.5.10.tar.gz \
  https://github.com/openssl/openssl/releases/download/openssl-3.5.10/openssl-3.5.10.tar.gz
shasum -a 256 ~/adjoe-lab/openssl-3.5.10.tar.gz
sh tools/build/build_android_openssl.sh ~/adjoe-lab/openssl-3.5.10.tar.gz ~/adjoe-lab/openssl-android-3.5.10
```

- **CA:** la CA pública `CA AbexaCloud` está dentro de cualquier sobre que sirve el endpoint (`caCertificatesPem`). Comprobar con `openssl s_client -connect beex-mobile-security.abexa.pe:443 -servername beex-mobile-security.abexa.pe -CAfile ca.crt` (`Verify return code: 0`) y calcular el pin de la hoja (`openssl x509 -pubkey | openssl pkey -pubin -outform der | openssl dgst -sha256 -binary | base64`). Pin actual: `TkYTqEOabdZvHC7kvVHvHLoQ77TTLNzWUb7BWF2vulk=`.
- **Clave de firma:** si la clave privada no está disponible, generar un par nuevo (`openssl genpkey -algorithm ed25519`). Eso obliga a publicar en el endpoint sobres firmados con la nueva, y los APK compilados con la clave anterior dejarán de aceptarlos.
- `policy/security-policy.json` = [`beex-security-manifest.example.json`](../../tools/build/manifests/beex-security-manifest.example.json) con las rutas a esos archivos.

## 3. Construir

```sh
(cd packages/adjoe_protections/example && flutter pub get && flutter build apk --config-only)  # genera gradlew
python3 tools/build/build_adjoe_example.py --policy ~/adjoe-lab/policy/security-policy.json \
  --openssl-dir ~/adjoe-lab/openssl-android-3.5.10 --output-dir ~/adjoe-lab/evidence/build-NNN \
  --app-id com.example.adjoe_protections_example --enable-armv7 --check-aab
cp packages/adjoe_protections/example/build/app/outputs/flutter-apk/app-release.apk ~/adjoe-lab/evidence/build-NNN/
```

Tarda unos 6 minutos. El ejemplo usa firma debug también en release.

## 4. Instalar y operar el equipo

```sh
S=SERIAL; PKG=com.example.adjoe_protections_example
adb -s $S shell getprop ro.product.cpu.abilist          # ¿admite 32 bits?
adb -s $S install -r --abi armeabi-v7a ~/adjoe-lab/evidence/build-NNN/app-release.apk   # o arm64-v8a
adb -s $S shell dumpsys package $PKG | grep primaryCpuAbi
adb -s $S shell input keyevent KEYCODE_WAKEUP; adb -s $S shell wm dismiss-keyguard
adb -s $S shell monkey -p $PKG -c android.intent.category.LAUNCHER 1
ADB_SERIAL=$S tools/lab/device_ui.sh tap "Verificar integridad"
ADB_SERIAL=$S tools/lab/device_ui.sh dump
```

- Botones del ejemplo: **Actualizar política remota**, **Volver a verificar y aplicar gate**, **Ver última verificación de pinning**, **Recoger señales**, **Verificar integridad**.
- Si el gate cierra la app, volverá el launcher (`dumpsys activity activities | grep ResumedActivity`). Revisar red, VPN activa (`dumpsys connectivity`, `OwnerUid`) y política guardada (`run-as $PKG ls no_backup` o `su -c` en equipos con root).
- La pantalla apagada hace fallar `device_ui.sh`; despertar el equipo antes de cada interacción.
- `flutter test` desinstala la app al terminar y deja `/data/local/tmp/sky.<paquete>.sha1`; reinstalar el APK de evidencia y borrar ese archivo.

## 5. Pruebas Flutter de integración (build debug, sin gate)

```sh
cd packages/adjoe_protections/example
flutter test integration_test/native_tls_test.dart -d $S --dart-define-from-file=~/adjoe-lab/tls-defines.json
flutter test integration_test/sdk_test.dart -d $S
```

`tls-defines.json`: `LAB_CA_BASE64`, `LAB_TLS_HOST`, `LAB_TLS_PIN`, opcionales `LAB_TLS_IP` (IP explícita) y `LAB_OTHER_CA_BASE64` (CA autofirmada distinta). Consumen el AAR publicado en Maven local por el último build. En un equipo con 64 bits Flutter instala debug como ARM64.

## 6. Política remota en el endpoint

El endpoint `https://beex-mobile-security.abexa.pe/security/pins` sirve `data/pins.json` del servicio `pins-service` (nginx, ver `tools/lab/pins-endpoint/`). Solo el propietario publica en el servidor.

1. Generar fixtures en `~/adjoe-lab/fixtures/` con `create_signed_policy.py` (vigentes) o `create_lab_pin_payload.py` + `sign_lab_update.py` (vencidos). Para firma alterada, cambiar un byte de `signatureBase64`. Todos deben terminar en salto de línea.
2. Publicar el archivo **byte a byte** y comprobar el hash servido: `curl -s https://beex-mobile-security.abexa.pe/security/pins | shasum -a 256`.
3. Para secuencias largas, un script que espere el hash servido esperado, pulse **Actualizar política remota**, lea la UI y el hash de `no_backup/signed-policy.json`. Las secuencias de la sesión del 28/12/2026 están en [07](07-evidencias.md).
4. Nunca publicar una versión menor que la ya aceptada por instalaciones reales: la rechazan como retroceso.

## 7. Equipo con root: instrumentación

```sh
adb -s $S shell 'su -c "/data/local/tmp/frida-server -D >/dev/null 2>&1 &"'     # o hluda-server
python3 tools/lab/frida_attach_signals.py $S 'ADB_SERIAL='$S' tools/lab/device_ui.sh tap "Recoger señales"; sleep 3; ADB_SERIAL='$S' tools/lab/device_ui.sh dump'
tools/lab/process_snapshot.sh $S /tmp/snap-limpio      # sin agente; repetir con agente y comparar con diff
python3 tools/lab/adjoe_integrity_device_tamper.py got --device $S --reference-dir REF --run 'CMD'
```

- Detener servidores sin `pkill -f` dentro de `su -c` (mata la propia shell): `su -c "kill $(pidof frida-server)"`.
- Trazador `ptrace`: compilar `tools/lab/ptrace_tracer.c` con el clang del NDK (`aarch64-linux-android29-clang`), copiarlo a `/data/local/tmp/` y ejecutarlo como root con `PID SEGUNDOS`.
- DenyList de Magisk para la app de prueba: `magisk --denylist add PKG && magisk --denylist enable`; revertir con `rm` y `disable` si estaba desactivada.

## 8. Al terminar

Dejar el equipo como se encontró: servidores Frida detenidos, binarios de laboratorio borrados, DenyList y VPN en su estado original, `svc power stayon false` si se activó. Registrar en [07](07-evidencias.md) qué fixture quedó publicado y qué política guardó cada equipo.
