# adjoe_protections — prototipo

Plugin Flutter y fachada Android para el laboratorio. El namespace es `io.adjoe.protections`; el mínimo de Android es API 29. Se generan bibliotecas para `armeabi-v7a` y `arm64-v8a`.

La fachada y fuentes nativas viven en `../adjoe_security_android`, que genera el AAR Maven `io.adjoe.protections:security-android:0.1.0` sin embedding Flutter. El plugin depende de ese artefacto y no compila sus fuentes directamente. El repositorio local del ejemplo es solo para desarrollo; antes de distribuir se necesita publicar el AAR en un repositorio Maven accesible y configurar dicho repositorio en cada app consumidora. No declarar un segundo AAR local equivalente junto con la dependencia Maven, pues duplicaría clases y bibliotecas.

El plugin requiere Flutter 3.44 o posterior. El ejemplo activa built-in Kotlin y requiere Flutter 3.47 o posterior; su integración se comprobó en debug en un emulador ARM64. Otros proyectos consumidores y versiones de Gradle aún requieren validación.

El adaptador Flutter ejecuta operaciones en un hilo de trabajo único; una solicitud distinta de `close` recibida mientras otra está activa responde `BUSY`. `close` queda encolada tras el trabajo anterior. La fachada Kotlin directa sigue siendo síncrona: una app Android nativa debe llamarla fuera del hilo principal. No se ha implementado timeout ni cancelación de una lectura en curso.

La API actual es provisional: `initialize()` prepara la instancia. `collectSignals()` observa el paquete, versión y SHA-256 de cada certificado firmante actual mediante `PackageManager`; sin configuración esperada devuelve `PACKAGE_IDENTITY` con `UNAVAILABLE/EXPECTED_IDENTITY_NOT_CONFIGURED`. Incluye el conjunto de firmantes actuales, no valida el historial de rotación. Un fallo de lectura produce `ERROR/READ_FAILED`. `verifyIntegrity()` ejecuta los checks de referencias compilados o devuelve `UNAVAILABLE` si ese AAR no tiene referencias configuradas. `close()` cierra la instancia y es repetible. Después de cerrar, una llamada de comprobación o inicialización falla con `CLOSED`. Las comprobaciones antes de inicializar fallan con `NOT_INITIALIZED`. Crear otra instancia Dart no crea una nueva instancia nativa: el canal actual comparte una instancia por motor Flutter; reiniciar después de `close()` aún no está implementado.

Opcionalmente, `initialize(expectedPackage: ..., expectedSigners: [...])` configura el paquete y el conjunto exacto de SHA-256 hexadecimales de los firmantes actuales esperados. Si ambos coinciden, `PACKAGE_IDENTITY` devuelve `CLEAR`; ante una diferencia devuelve `DETECTED/IDENTITY_DIFFERENT`. Los dos argumentos deben estar presentes y cada digest debe tener 64 caracteres hexadecimales; entradas inválidas producen `INVALID_ARGUMENT`. La referencia debe prepararse para cada variante y firmante de distribución; no se debe tomar la observación de la misma ejecución como referencia de producción. La comparación es local y puede ser manipulada. La rotación de firma y el historial aún no están implementados.

`collectSignals()` incluye `ROOT_SU_PATH`: examina con `lstat` cuatro rutas fijas (`/system/bin/su`, `/system/xbin/su`, `/sbin/su`, `/su/bin/su`) sin ejecutar archivos ni solicitar privilegios. `DETECTED` indica al menos una entrada visible; `CLEAR` significa que no se encontraron entradas en esas cuatro rutas y que las consultas terminaron sin errores de acceso, no que el equipo carezca de root. `UNAVAILABLE` indica acceso denegado sin una detección positiva; `ERROR` indica otro error de lectura sin detección positiva. Un resultado positivo puede tener observabilidad `PARTIAL` si otra ruta no pudo leerse. La señal informa cantidades, no rutas encontradas; no detecta todos los métodos de root ni valida que una entrada sea ejecutable o funcione. Falta ensayar casos positivos y negativos controlados y root oculto.

`ANDROID_DEBUG_BUILD` observa `Build.TYPE`: informa `DETECTED` para `userdebug` o `eng`, `CLEAR` para `user` y `UNAVAILABLE` para valores desconocidos. Es contexto de compilación, no una prueba de root ni de Frida; puede ser normal en emuladores y equipos de desarrollo y el valor puede manipularse.

`TRACER_PID` lee `TracerPid` de `/proc/self/status` mediante `libadjoe_protection.so` y JNI: `DETECTED` indica un trazador informado por el sistema; `CLEAR` indica valor cero en el momento de lectura. Una lectura fallida o formato inválido produce `ERROR` o `UNAVAILABLE`. El SDK no transmite el PID. La depuración legítima puede generar la señal; un cero no descarta Frida y un entorno manipulado puede falsificar el resultado.

`FRIDA_MODULE_MARKERS` examina los nombres de los mapeos con ruta o etiqueta en `/proc/self/maps` y cuenta nombres distintos que contienen `frida-agent` o `frida-gadget`, sin devolver rutas. `DETECTED` indica una coincidencia textual y puede ser un falso positivo; `CLEAR` solo significa que esos marcadores no aparecieron. Agentes con otros nombres, mapeos anónimos sin etiqueta o resultados manipulados pueden no detectarse. Los fallos de lectura producen `ERROR` o `UNAVAILABLE`.

En un ensayo debug Android 13 ARM64 con Frida 17.26.0, esta señal pasó de `CLEAR` a `DETECTED` (una ruta coincidente) al conectar un agente y volvió a `CLEAR` tras retirarlo; `TRACER_PID` permaneció en `CLEAR`. El test `integration_test/instrumentation_observation_test.dart` abre ventanas de observación; por sí solo no instala ni verifica la presencia de un agente. Este resultado no demuestra detección de todos los agentes ni de nombres alterados.

La lectura está limitada a 4.194.304 caracteres y 16.384 por línea. Un límite excedido o un formato inválido, incluido un final de línea incompleto, produce `ERROR`; una lectura de mapas no es una instantánea atómica ni permite demostrar que no haya cambios durante la consulta.

`ACTIVE_NETWORK_VPN` y `ACTIVE_NETWORK_PROXY` consultan, respectivamente, el transporte VPN y el proxy HTTP configurado de la red predeterminada que Android expone a esta app mediante `ConnectivityManager`. El check VPN no identifica el proveedor ni el protocolo: `DETECTED` significa únicamente que esa red tiene transporte VPN. Un túnel WireGuard activo en el equipo anfitrión no implica que Android lo vea; además, split tunneling puede excluir esta app y hacer que vea la red subyacente. `CLEAR` solo describe lo visible para la app en ese instante. Si no hay red, cambió durante la consulta o faltan permisos, devuelven `UNAVAILABLE`. No se reportan dirección ni puerto de proxy; el check no detecta todos los proxies, VPN o interceptaciones. El AAR declara `ACCESS_NETWORK_STATE`, que se fusiona con el manifiesto consumidor.

`DEFAULT_HTTP_PROXY` consulta por separado el proxy predeterminado que Android expone a la app mediante `ConnectivityManager.getDefaultProxy()`. Puede coincidir con `ACTIVE_NETWORK_PROXY` o reflejar una configuración distinta, como un proxy global. Ambos son señales relacionadas y no deben sumarse como evidencias independientes. No garantiza que Dart, WebView u otro cliente siga esa configuración, ni detecta un proxy transparente.

## Handshake TLS nativo experimental

`verifyNativeTls` ejecuta un handshake en `libadjoe_protection.so` con OpenSSL: CA privada indicada, SNI, nombre DNS y SHA-256 SPKI del certificado hoja. Exige al menos dos pins distintos `sha256/BASE64`. `MATCH/PIN_MATCH` indica que la conexión de prueba satisfizo esas comprobaciones; `MISMATCH/PIN_MISMATCH` indica pin distinto. Un fallo de CA/hostname da `ERROR/TLS_OR_CERTIFICATE_ERROR` y un fallo de red puede dar `ERROR/NETWORK_ERROR`. Sin dependencia TLS compilada devuelve `UNAVAILABLE/NATIVE_TLS_UNAVAILABLE`.

`configureNativeTls` almacena una política por dominio **solo en memoria** y `verifyConfiguredNativeTls` la utiliza. Una llamada posterior puede reemplazarla; el SDK no autentica ni persiste esa actualización. Usar solo configuración confiable hasta implementar la política firmada. El pin de respaldo de laboratorio es ficticio y no cubre una rotación real. El parámetro opcional `connectIp` acepta una IP literal para conectar cuando se controle la resolución; el hostname de la política sigue siendo el utilizado para SNI y verificación de certificado. En condiciones normales omitirlo.

La conexión de prueba no envía HTTP y no protege conexiones HTTPS o MQTT posteriores. La comprobación de referencias puede cubrir regiones generadas de `libadjoe_protection.so` si el AAR se compila con esas referencias; el build sin `adjoeIntegrityReferenceDir` conserva un stub que devuelve `INTEGRITY_REFERENCE_NOT_CONFIGURED`. `getaddrinfo` puede bloquearse sin plazo definido; los plazos de socket son por intento y no una duración máxima global. La verificación de integridad todavía no está incorporada al gate de arranque.

Para construir el AAR con TLS, generar OpenSSL 3.5.10 para ambas ABI con `tools/build/build_android_openssl.sh` y publicar desde el directorio raíz:

```sh
packages/adjoe_protections/example/android/gradlew -p packages/adjoe_security_android \
  -PadjoeOpenSslDir=/ruta/a/openssl-android publishReleasePublicationToLocalSdkRepository
```

El directorio debe contener `arm64-v8a` y `armeabi-v7a`, cada uno con `include/openssl`, `lib/libssl.a` y `lib/libcrypto.a`. Sin esa propiedad se compila el SDK sin cliente TLS. Las bibliotecas de OpenSSL no se incluyen en el repositorio; hay que gestionar su procedencia, licencia y actualizaciones para distribución.

### CA compiladas por dominio

Un manifiesto JSON de build establece las CA públicas admitidas por nombre DNS exacto. Cada archivo PEM debe contener un solo certificado de CA; las rutas relativas se resuelven desde el directorio del manifiesto. Se admiten hasta 32 dominios y hasta ocho CA distintas por dominio:

```json
{
  "schemaVersion": 1,
  "domains": [
    {
      "alias": "PAYMENTS_API",
      "host": "api.example.com",
      "caCertificates": ["ca-actual.crt", "ca-siguiente.crt"],
      "pins": ["sha256/AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=", "sha256/AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI="]
    }
  ]
}
```

Desde la raíz del proyecto, CI o un script puede generar el header y compilar el AAR:

```sh
python3 tools/build/generate_embedded_ca.py /ruta/manifiesto-ca.json \
  --output /ruta/generados/embedded_ca.h
packages/adjoe_protections/example/android/gradlew -p packages/adjoe_security_android \
  -PadjoeOpenSslDir=/ruta/openssl-android \
  -PadjoeCaHeader=/ruta/generados/embedded_ca.h \
  publishReleasePublicationToLocalSdkRepository
```

La ruta del header debe ser absoluta. `alias` es un identificador único en mayúsculas, de 2 a 32 caracteres, con letras, dígitos o guion bajo. Cada entrada exige entre dos y ocho pins SPKI SHA-256 distintos; los pins del ejemplo son ficticios y deben sustituirse por el activo y un respaldo real. El generador rechaza claves privadas, certificados que no sean CA, duplicados y dominios con comodines. CI debe regenerar el header cada vez que cambie el manifiesto o un certificado, y mantener separados los artefactos por variante y aplicación. Las CA son públicas: incluirlas en el ELF no las hace secretas ni evita su sustitución en un dispositivo comprometido. Rotar una CA compilada requiere reconstruir y distribuir el SDK/app; incluir la CA siguiente antes del cambio permite solapar ambas.

En Flutter, después de `initialize`, se usa el dominio con sus pins de hoja:

```dart
final result = await sdk.verifyEmbeddedNativeTls(
  host: 'api.example.com',
  pins: ['sha256/PIN_ACTUAL_BASE64', 'sha256/PIN_RESPALDO_BASE64'],
);
```

Los valores del ejemplo son marcadores y deben reemplazarse por hashes SPKI SHA-256 válidos. Para un dominio ausente devuelve `UNAVAILABLE/EMBEDDED_CA_NOT_CONFIGURED`. La verificación por alias y su ejecución automática en `initialize` aún no están conectadas al SDK ni verificadas; la API anterior sigue recibiendo pins en ejecución. El último cambio al formato del manifiesto también requiere recompilar y verificar el SDK. La prueba Android ARM64 anterior utilizó dos CA por dominio, incluyendo la CA del servidor del usuario, y rechazó un pin distinto. La resolución DNS del emulador falló y se usó una IP de conexión de laboratorio sin alterar la verificación del hostname.

### Actualización remota y gate de arranque

El formato completo del manifiesto de build, el JSON firmado remoto, la rotación y el orden de ejecución están documentados en [pinning-nativo-y-actualizacion.md](../../docs/security-work/pinning-nativo-y-actualizacion.md). El ejemplo de manifiesto está en `tools/build/manifests/beex-security-manifest.example.json`; el header que produce se compila dentro del ELF. `update.endpointAlias`, `update.path` y la clave Ed25519 pública se incorporan al mismo header.

`enforceStartupPinning(alias: 'PAYMENTS_API')` intenta refrescar la política firmada y luego exige un handshake TLS nativo exitoso con el alias. La política remota solo puede actualizar aliases y hosts ya permitidos en el manifiesto compilado. Antes de guardar una versión nueva, el SDK comprueba por TLS que la CA y los pins recibidos para el alias de actualización coinciden con el servidor; si no, devuelve `POLICY_PINS_UNVERIFIED` y conserva la política anterior. El plugin de Flutter llama `finishAffinity()` si la comprobación final no devuelve `OK`; una descarga rechazada no bloquea si la política guardada todavía pasa su verificación TLS. Ante falta de red durante esa verificación final (`NETWORK_ERROR`), el comportamiento se fija al compilar con `startupGate.onNetworkError` en el manifiesto de política: `CLOSE_APP` (por defecto) cierra la tarea; `NOTIFY_APP` devuelve `status: BLOCKED`, `reasonCode: NETWORK_ERROR`, `action: NOTIFY_APP` sin cerrar, y la app debe mostrar su propio aviso y no continuar con operaciones protegidas. Errores de pin, CA, hostname o política siempre cierran. Esta opción no forma parte de la política remota firmada. El cierre termina la tarea Android, pero no garantiza que Android destruya inmediatamente el proceso.

`getLastPinningCheck('PAYMENTS_API')` devuelve en memoria la hora UTC del último intento, la del último éxito y el resultado. Un fallo no borra la hora del éxito anterior; `close()` limpia el estado y al reiniciar el proceso empieza vacío. Es telemetría basada en el reloj local, no prueba de integridad ni autorización para una solicitud sensible.

`verifyIntegrity()` devuelve checks separados `FUNCTION_CODE`, `EXECUTABLE_SEGMENTS` y `GOT_REFERENCES`, con estado agregado `MATCH`, `MISMATCH`, `ERROR` o `UNAVAILABLE`. Para el prototipo de F06–F08, la referencia apunta a `libadjoe_protection.so` y se genera a partir del ELF que se va a empaquetar. Los headers son específicos de ese artefacto/variante y solo hay configuración inicial para ARM64. No se debe distribuir un AAR sin regenerar/verificar referencias para el ELF que contiene.

`EMULATOR_BUILD_MARKERS` comprueba marcadores seleccionados en `Build.FINGERPRINT`, `Build.MODEL` y `Build.HARDWARE`; devuelve identificadores de marcadores, sin enviar los valores completos. `DETECTED` es un indicio, no una prueba de fraude; `CLEAR` solo indica que esos marcadores no coincidieron. Propiedades ausentes dan `UNAVAILABLE`, salvo que alguna otra ya haya producido una detección, en cuyo caso la observabilidad es `PARTIAL`. Los valores pueden ser manipulados y también existen emuladores legítimos.

`libadjoe_protection.so` implementa la lectura nativa de `TracerPid` y, cuando se compila con OpenSSL, el handshake TLS. `libadjoe_integrity.so` contiene F06–F08 cuando se le suministra un directorio de referencias compiladas; sin esa configuración usa el stub. Las referencias y las señales de integridad se pueden manipular junto con el proceso y aún no constituyen una atestación al backend. La verificación de integridad aún no forma parte del gate de arranque ni de operaciones BeexAPP.

Para ejecutar la app de ejemplo en un Android conectado, desde `example/`, primero publicar el AAR en el repositorio local del proyecto:

```sh
android/gradlew -p ../../adjoe_security_android publishReleasePublicationToLocalSdkRepository
flutter pub get
flutter run -d <id-del-dispositivo>
```

La pantalla permite ejecutar las cuatro operaciones y ver sus respuestas o errores. No envía información a ningún servidor. Para Android nativo, `SecuritySdk` es la fachada inicial; todavía falta un consumidor de ejemplo y validar la distribución del AAR.
