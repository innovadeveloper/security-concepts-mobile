# Propuesta de herramienta y pipeline del SDK

Estado: diseño con un prototipo local para el ejemplo Flutter. El destino previsto de distribución es Nexus; la publicación allí todavía no está implementada.

## Qué se entrega

- `security-android.aar`: fachada Kotlin y bibliotecas `libadjoe_protection.so` y `libadjoe_integrity.so` por ABI incluida. Android nativo lo consume directamente.
- `adjoe_protections`: plugin Flutter que consume el AAR. Una app Flutter necesita ambos componentes resueltos como dependencias.
- Por build: manifiestos validados, referencias, hashes, versiones de herramientas y resultados de verificación. Son evidencia de construcción, no secretos ni atestaciones del dispositivo.

Hoy el AAR se publica en un repositorio Maven **local**, no en Nexus. ARM64 dispone de verificaciones F06–F08; ARMv7 depende de una opción experimental y devuelve `UNAVAILABLE` cuando se compila sin ella.

Actualización experimental: `--enable-armv7` en `build_adjoe_example.py` genera referencias ELF32 ARM e incluye un verificador ARMv7 real, en vez del stub. En el Samsung A16 con la app instalada explícitamente como `armeabi-v7a`, los tres checks dieron `MATCH`. Esta es una prueba de línea base; no se han probado todavía alteración/restauración ni dispositivos y versiones suficientes para producción. Sin esa opción, ARMv7 continúa devolviendo `UNAVAILABLE`.

## Familia de herramientas

La carpeta actual es `tools/build/`. Propuesta: convertir sus componentes de producto en un paquete versionado, por ejemplo `tools/sdk_builder/`, con una CLI única; mantener el código fuente C++, Kotlin y Flutter en sus módulos actuales. No mover archivos todavía: hay rutas y comandos existentes que dependen de ellos.

| Función de la herramienta | Componentes actuales | Estado |
| --- | --- | --- |
| Validar política inicial y generar header | `generate_embedded_ca.py` | Implementado: aliases, hosts, CA, pins y configuración de actualización. |
| Validar configuración de integridad | `reference_manifest.py` y manifiesto por target | Implementación inicial ARM64 y un objetivo. |
| Generar referencias de función, segmentos y GOT | `generate_f06_reference.py`, `generate_f07_reference.py`, `generate_f08_reference.py`, `generate_integrity_references.py` | Implementado para ELF ARM64 dentro de un APK; falta orquestación general por variante y app. |
| Cotejar artefacto final | `verify_debug_references.py`, `verify_adjoe_apk.py` | Implementación inicial para APK; aún no valida splits ni demuestra que todos los headers cotejados estén incorporados en el verificador. |
| Crear y firmar actualización de política | `create_lab_pin_payload.py`, `sign_lab_update.py` | Herramientas de laboratorio; falta convertirlas en flujo operativo con gestión de claves. |
| Ejecutar pruebas | `test_*.py` y pruebas Android/Flutter | Usarlas en CI; no son dependencias de ejecución del SDK. |
| Orquestar el ejemplo en dos etapas | `build_adjoe_example.py` | Prototipo local para el ejemplo Flutter release; repositorio Maven local y referencias ARM64. |

`tools/lab/` permanece como laboratorio de pruebas autorizadas y no se necesita para generar el SDK. Python y estas herramientas se ejecutan en el servidor de construcción; no se empaquetan dentro del AAR ni de la app.

## Formulario y configuración

El formulario debería crear una solicitud de build versionada con: identificador de aplicación y versión de SDK, variante/flavor, ABI, aliases y DNS exactos, CA públicas PEM, al menos dos pins SPKI reales por dominio, alias y ruta del endpoint de actualización, y clave pública Ed25519. El manifiesto actual de CA ya representa buena parte de esos campos; la asociación multiapp, variantes, acciones de política y ABI por build necesita implementación y validación adicional.

El servidor valida los datos, guarda una copia inmutable de cada solicitud y lanza un job aislado con versiones fijadas de JDK, Android SDK/NDK, CMake, Python y OpenSSL Android. Los certificados de CA son públicos; la clave privada Ed25519 de firma de actualizaciones se mantiene fuera del formulario, del repositorio, del AAR y de los logs.

## Flujo A: construir el SDK personalizado

```mermaid
flowchart TD
    A[Formulario: app, variante, ABI, dominios, CA, pins] --> B[Validar y guardar manifiesto de build]
    B --> C[Generar header de CA, pins y actualización]
    C --> D[Compilar libadjoe_protection por ABI]
    D --> E[Empaquetar artefacto candidato con el ELF objetivo]
    E --> F[Generar referencias F06, F07 y F08 desde ese ELF]
    F --> G[Compilar libadjoe_integrity con referencias]
    G --> H[Ensamblar AAR y plugin Flutter]
    H --> I[Comprobar ELF final, referencias y pruebas]
    I --> J{Resultado}
    J -->|Correcto| K[Guardar evidencia y preparar publicación en Nexus]
    J -->|Error| L[Fallar job y conservar diagnóstico]
```

El proceso necesita dos etapas para evitar una dependencia circular: primero se obtiene el ELF de protección; después se generan sus referencias y se compila integridad. Los generadores actuales leen un APK, por lo que el candidato intermedio debe contener ese ELF. Tras armar el artefacto final hay que comprobar que el ELF de protección no cambió y que el verificador corresponde a las referencias usadas. Si cambia, se regeneran referencias y se repite el proceso; se debe fijar un límite de intentos y fallar si no converge.

Prototipo ejecutable desde la raíz, con OpenSSL 3 disponible en `PATH` y OpenSSL Android compilado para ambas ABI configuradas:

```sh
python3 tools/build/build_adjoe_example.py \
  --policy /ruta/manifiesto-ca.json \
  --openssl-dir /ruta/openssl-android \
  --output-dir /ruta/directorio-nuevo \
  --app-id com.example.adjoe_protections_example
```

Construye el AAR provisional en el repositorio Maven local, construye el APK release de ejemplo y repite hasta tres veces la generación de referencias y compilación si la verificación final falla. El comando compara las bibliotecas de ambas ABI entre el AAR y el APK final, copia el AAR validado a `output-dir/security-android.aar` y conserva el header, referencias y un registro de hashes. `app-id` es una etiqueta de evidencia, no valida ni configura el identificador Android. El job ejecuta `flutter clean` y `flutter pub get`, y modifica el repositorio Maven local del proyecto; no permite jobs concurrentes sobre el mismo checkout ni publica a Nexus. La referencia inicial contiene un stub y no es un artefacto de distribución.

`--variant` de los generadores describe la referencia; la variante del AAR y la variante de la app consumidora deben registrarse explícitamente: una app debug puede consumir un AAR release. Actualmente CMake busca headers `generated/release` para el AAR release, aunque se pruebe desde un APK debug. No asumir que las variantes son intercambiables porque hayan producido el mismo ELF en una prueba.

Salida prevista: AAR por configuración aprobada, plugin Flutter compatible, manifiestos y versiones de build, referencias exactas usadas al compilar, hashes de artefactos y reporte. El proceso CI debe fallar si faltan referencias, hay diferencias, se incluye el stub cuando la política exige integridad o faltan pruebas obligatorias. La presencia del digest en el verificador es una comprobación inicial; falta establecer una vinculación verificable de todas las referencias con el binario compilado.

## Flujo B: actualizar CA y pins de forma remota

1. Operador prepara una política con versión creciente, vigencia, CA y pins de respaldo reales para aliases y hosts permitidos por el build inicial.
2. El sistema valida el contenido y el plan de solapamiento entre certificados/pins antiguos y nuevos.
3. Un servicio de firma autorizado firma los bytes exactos con la clave privada Ed25519; el SDK contiene solo la clave pública correspondiente.
4. El backend publica el sobre firmado en el endpoint configurado. El cliente nativo valida TLS y pin, firma, esquema, vigencia y versión antes de persistirlo y usarlo.
5. Monitorear aceptación y errores; ensayar recuperación antes de retirar la CA o el pin anterior. Definir el procedimiento para política guardada vencida, reinstalación y pérdida de conectividad.

Comando local para preparar el JSON firmado (segundos Unix UTC, OpenSSL 3 en `PATH`):

```sh
python3 tools/build/create_signed_policy.py \
  --baseline /ruta/manifiesto-original.json \
  --policy /ruta/manifiesto-actualizado.json \
  --private-key /ruta/segura/ed25519-private.pem \
  --version 2 --not-before 1798416000 --not-after 1830038400 \
  --output /ruta/salida/pins.json
```

Sustituir las fechas por una ventana vigente y la versión por una superior a la aceptada por los clientes. El comando exige aliases/hosts iguales al manifiesto original y que la clave privada corresponda a la clave pública configurada en ese manifiesto; no conoce el estado almacenado en cada dispositivo ni verifica el solapamiento operativo de certificados. Produce el JSON firmado y no lo publica. La clave privada no debe colocarse en el servidor web.

Este flujo no requiere recompilar para cada política admitida. Cambiar la clave pública de firma, ampliar hosts permitidos o cambiar la base compilada puede requerir un SDK/app nuevo según el contrato actual. La protección local contra retroceso no sobrevive necesariamente al borrado de datos o a la manipulación del dispositivo.

## Flujo C: app consumidora y artefacto final

La app obtiene la versión del SDK desde Nexus, compila y firma su APK/AAB y ejecuta la comprobación final con las referencias conservadas del build. Para AAB se deben generar e inspeccionar los APK/splits relevantes para cada ABI; esta parte aún no está implementada. El pipeline debe archivar hashes, reportes y procedencia sin archivar claves privadas. La firma de la app y la identidad del paquete son observaciones separadas de las referencias de memoria.

El procedimiento propuesto para una futura descarga y prueba real de Play está en [prueba-google-play.md](prueba-google-play.md).

### Contenido nativo del AAB

Para comprobar el módulo `base` del AAB contra las referencias ARM64 que se compilaron en el AAR:

```sh
python3 tools/build/verify_adjoe_aab.py /ruta/app-release.aab \
  --variant release --manifest tools/build/manifests/adjoe-integrity-reference-v1.json \
  --reference-dir /ruta/build/references/generated/release
```

Por defecto falla si encuentra ARMv7, porque no cuenta con verificación de integridad. `--allow-unavailable-armv7` habilita expresamente una comprobación parcial y sigue notificando `UNAVAILABLE`. Se cotejan las dos bibliotecas del módulo base ARM64, se rechazan duplicados en otros módulos y se limita el tamaño de los archivos extraídos. Se probó con un AAB real del ejemplo y con una copia cuyo ELF ARM64 fue modificado: esta última se rechazó. Este control no verifica la firma ni los APK derivados del AAB.

El prototipo `build_adjoe_example.py` acepta `--check-aab` para generar y comprobar el AAB después del APK. Cuando se desea aceptar expresamente ARMv7 sin integridad, añadir también `--allow-unavailable-armv7`; el registro de build incluye el hash del AAB y ese estado. Sin esa aceptación el flujo falla al detectar ARMv7 no soportado.

Con un APK y las referencias de la variante release del AAR ya conservadas:

```sh
python3 tools/build/verify_adjoe_apk.py /ruta/app-final.apk \
  --variant release --manifest tools/build/manifests/adjoe-integrity-reference-v1.json \
  --reference-dir /ruta/build/references/generated/release
```

`--variant` describe la referencia utilizada para el AAR, que puede ser release aun si el APK consumidor es debug. Este comando comprueba el APK, no construye ni firma la app. El cotejo sigue limitado a ARM64 y la presencia del digest no prueba todas las referencias compiladas.

### APK separados por ABI

El ejemplo puede generar APK separados para las ABI incluidas en el AAR:

```sh
cd packages/adjoe_protections/example
flutter build apk --release --split-per-abi --target-platform android-arm,android-arm64 --no-pub
cd ../../..
python3 tools/build/verify_adjoe_splits.py \
  packages/adjoe_protections/example/build/app/outputs/flutter-apk/app-arm64-v8a-release.apk \
  packages/adjoe_protections/example/build/app/outputs/flutter-apk/app-armeabi-v7a-release.apk \
  --variant release --manifest tools/build/manifests/adjoe-integrity-reference-v1.json \
  --reference-dir /ruta/build/references/generated/release \
  --armv7-reference-dir /ruta/build/references-armv7/generated/release
```

Con `--armv7-reference-dir`, el comando también coteja las referencias experimentales ARMv7 con el ELF y comprueba que el verificador contenga su digest. También acepta un APK que solo contenga ARMv7 cuando se proporciona esa opción. Sin referencias ARMv7, falla si encuentra esa ABI salvo que se indique expresamente `--allow-unavailable-armv7`. El script exige ambas bibliotecas de cada ABI en un mismo APK y rechaza duplicados. No comprueba identidad, firma ni integridad del conjunto instalado; el digest no demuestra que todas las referencias estén compiladas. La prueba reciente usó el APK release universal y un ZIP de laboratorio con sus bibliotecas ARMv7, no splits generados por bundletool.

### Conjuntos `.apks` derivados de AAB

Se generó un archivo `.apks` del AAB del ejemplo con bundletool 1.18.3 y firma debug de laboratorio. Para validar un conjunto seleccionado dentro del archivo, usar la ruta a `aapt` y `apksigner` del Android SDK y los valores esperados de la app y del certificado firmante:

```sh
python3 tools/build/verify_adjoe_apks.py /ruta/app.apks \
  --member splits/base-master.apk --member splits/base-arm64_v8a.apk \
  --aapt /ruta/build-tools/aapt --apksigner /ruta/build-tools/apksigner \
  --package com.example.adjoe_protections_example --version-code 1 \
  --signer-sha256 HUELLA_ESPERADA_64_HEX \
  --variant release --manifest tools/build/manifests/adjoe-integrity-reference-v1.json \
  --reference-dir /ruta/build/references/generated/release \
  --required-split config.arm64_v8a
```

Los nombres de miembros son ejemplos: listarlos del `.apks` generado y seleccionar el conjunto apropiado para el dispositivo. El comando extrae solo los miembros explícitos a un directorio temporal y llama a `verify_adjoe_install_set.py`, que verifica firma, un único firmante esperado, paquete, `versionCode`, base, nombres únicos y splits requeridos explícitamente, además de las referencias ARM64. En las pruebas de laboratorio pasaron dos conjuntos ARM64 y se rechazaron firmante incorrecto, split ausente y duplicado. No interpreta `toc.pb`, no selecciona todos los conjuntos automáticamente ni garantiza que no falten otros splits de idioma, densidad o módulos. La firma esperada debe venir de una fuente confiable de configuración de CI, no del archivo que se está comprobando.

Para comprobar un perfil de dispositivo concreto, `verify_adjoe_device_apks.py` usa bundletool para seleccionar el conjunto desde `.apks`, lo valida y compara ambas bibliotecas ARM64 con las del AAB:

```sh
python3 tools/build/verify_adjoe_device_apks.py \
  --aab /ruta/app.aab --apks /ruta/app.apks --device-spec /ruta/dispositivo.json \
  --bundletool-jar /ruta/bundletool-all.jar \
  --aapt /ruta/build-tools/aapt --apksigner /ruta/build-tools/apksigner \
  --package com.example.adjoe_protections_example --version-code 1 \
  --signer-sha256 HUELLA_ESPERADA_64_HEX --variant release \
  --manifest tools/build/manifests/adjoe-integrity-reference-v1.json \
  --reference-dir /ruta/build/references/generated/release
```

El perfil se obtiene con `bundletool get-device-spec`; el `.apks` debe generarse previamente con `bundletool build-apks` usando una clave de prueba o de distribución apropiada. Alternativamente `--bundletool-classpath-file` acepta un classpath Java completo en lugar del jar ejecutable. El comando actual exige que el perfil seleccione ARM64, coteja el certificado contra la huella esperada y no comprueba la firma del AAB ni afirma que Google Play entregue los mismos APK. En un Samsung A16 físico con Android 16 se seleccionaron y verificaron dos APK ARM64; instalados en el equipo, los tres checks reportaron `MATCH`. Falta automatizar la matriz de perfiles y validar la firma de distribución Play.

Para generar un `.apks` temporal desde el AAB y comprobar varios perfiles ARM64 en una sola ejecución se puede usar:

```sh
python3 tools/build/verify_adjoe_delivery.py --aab /ruta/app.aab \
  --device-spec /ruta/perfil-a16.json --device-spec /ruta/perfil-emulador.json \
  --bundletool-jar /ruta/bundletool-all.jar --aapt2 /ruta/build-tools/aapt2 \
  --aapt /ruta/build-tools/aapt --apksigner /ruta/build-tools/apksigner \
  --package com.example.adjoe_protections_example --version-code 1 \
  --signer-sha256 HUELLA_ESPERADA_64_HEX --variant release \
  --manifest tools/build/manifests/adjoe-integrity-reference-v1.json \
  --reference-dir /ruta/build/references/generated/release \
  --allow-unavailable-armv7 --debug-signing --report /ruta/nuevo-reporte.json
```

`--debug-signing` utiliza la clave debug local solo para laboratorio. Para otra clave se requiere `--keystore`, `--key-alias` y `--keystore-password-file`; opcionalmente `--key-password-file`. Las contraseñas se suministran en archivos y no en argumentos en texto plano. El resultado solo se escribe si todos los perfiles pasan; cada perfil se identifica en el reporte por el SHA-256 de su archivo. La herramienta no verifica la firma del AAB, no demuestra que esos perfiles cubran todos los dispositivos ni valida la entrega firmada por Google Play. `--allow-unavailable-armv7` debe ser una decisión explícita: un perfil que seleccione solo ARMv7 falla, ya que no se ha implementado la integridad de 32 bits.

Una ejecución con los perfiles reales del Samsung A16 y del emulador seleccionó ARM64 y pasó; al indicar una huella incorrecta falló y no se creó reporte de éxito. La firma de prueba y la de los APK que sirva Google Play pueden ser distintas.

### Estado ARMv7

El AAR incluye `libadjoe_protection.so` y un `libadjoe_integrity.so` para ARMv7. Cuando no se compila con referencias de esa ABI, el segundo es un stub y `verifyIntegrity()` devuelve `UNAVAILABLE`. Un teléfono con procesador ARM64 puede ejecutar la app en 64 bits: comprobar la ABI de la app, no solo el modelo o la arquitectura del procesador.

Avance posterior: el generador experimental `generate_armv7_references.py` maneja ELF32, funciones Thumb y `R_ARM_JUMP_SLOT`; los headers se pasan con `-PadjoeArmv7IntegrityReferenceDir=...`. El pipeline de ejemplo puede habilitarlos con `--enable-armv7 --check-aab`. El A16 ejecutó el APK `armeabi-v7a` y los tres checks mostraron `MATCH`; faltan ensayos de alteración y restauración en 32 bits, pruebas de error y una matriz de dispositivos. Los scripts de verificación de splits/Play aún se centran en ARM64 y no deben interpretar el ARMv7 experimental como cobertura completa.

## Orden de trabajo

1. **SW-303 [~]:** automatizar la construcción en dos etapas y asociar referencias a app, configuración, variante y ABI; empezar con ARM64 y el ejemplo Flutter.
2. **SW-304 [~]:** conectar la verificación al pipeline real, vincular referencias compiladas y cubrir APK final y splits AAB. Fallar explícitamente cuando falta cobertura exigida.
3. **SW-305 [ ]:** definir y reportar identidad de archivo, hash ELF y certificado firmante como observaciones distintas.
4. **SW-401–403 [ ]:** integrar ejecución tras carga, reanudación y antes de operación sensible, con edad de resultado y control de concurrencia.
5. **SW-701–704 [ ]:** ensayar en los Samsung A05 y A16 y otros equipos, completar distribución Nexus y documentación operativa. El soporte ARMv7 y sus pruebas permanecen pendientes.

El servicio web, la CLI unificada multiapp, la automatización del flujo B, Nexus y el pipeline de CI descritos son trabajo futuro. La integración de BeexApp y del backend de pagos sigue después de validar el SDK en las apps de ejemplo.
