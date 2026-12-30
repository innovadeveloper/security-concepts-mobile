# 05 — Pipeline de construcción, verificación y distribución

Cubre SW-104, SW-303, SW-304 y la prueba de Google Play. Procedimiento paso a paso en la [guía de laboratorio](06-guia-laboratorio.md).

## Artefactos

- `security-android.aar`: fachada Kotlin + `libadjoe_protection.so` y `libadjoe_integrity.so` por ABI. Lo consume Android nativo directamente.
- `adjoe_protections`: plugin Flutter que consume el AAR (`io.adjoe.protections:security-android:0.1.0`).
- Evidencia por build: manifiestos, header de política, referencias, hashes y versiones de herramientas (`build-record.json`). No son secretos ni atestaciones.

Hoy el AAR se publica en Maven **local** (`packages/adjoe_security_android/build/repository/`). Nexus es el destino previsto y no está configurado. La clave privada Ed25519 nunca entra en el repositorio, el AAR, los logs ni el formulario de build.

## Herramientas (`tools/build/`)

| Función | Componentes | Estado |
|---|---|---|
| Política de build → header | `generate_embedded_ca.py` | Implementado (aliases, hosts, CA, pins, actualización, `startupGate`). |
| Referencias ARM64 | `generate_f06/f07/f08_reference.py`, `generate_integrity_references.py`, `reference_manifest.py` | Implementado; un objetivo. |
| Referencias ARMv7 | `generate_armv7_references.py`, `verify_armv7_references.py` | Experimental. |
| Cotejo de artefactos | `verify_adjoe_apk.py`, `verify_adjoe_splits.py`, `verify_adjoe_aab.py`, `verify_adjoe_apks.py`, `verify_adjoe_install_set.py`, `verify_adjoe_device_apks.py`, `verify_adjoe_delivery.py` | ARM64 completo; ARMv7 en APK/splits/AAB, no en conjuntos de entrega. |
| Política remota | `create_signed_policy.py`, `create_lab_pin_payload.py`, `sign_lab_update.py` | Laboratorio; falta flujo operativo con gestión de claves. |
| Orquestación | `build_adjoe_example.py` | Prototipo para el ejemplo Flutter. |
| OpenSSL Android | `build_android_openssl.sh` | OpenSSL 3.5.10 con digest fijado, API 24 por defecto, ambas ABI. |
| Pruebas de host | `test_*.py` | Firma, HTTP, política, almacenamiento, generador. |

`tools/lab/` es laboratorio de pruebas autorizadas; no se necesita para generar el SDK.

## Flujo A: construir el SDK

```mermaid
flowchart TD
    A[Manifiesto de build: app, variante, ABI, dominios, CA, pins, gate] --> B[Validar y generar header]
    B --> C[Compilar libadjoe_protection por ABI]
    C --> D[APK candidato con el ELF objetivo]
    D --> E[Generar referencias F06-F08 desde ese ELF]
    E --> F[Compilar libadjoe_integrity con referencias]
    F --> G[AAR + APK final]
    G --> H{ELF final igual y referencias coinciden?}
    H -->|Sí| I[Guardar evidencia; publicar Maven local / Nexus]
    H -->|No, hasta 3 intentos| E
```

```sh
python3 tools/build/build_adjoe_example.py \
  --policy /ruta/security-policy.json --openssl-dir /ruta/openssl-android-3.5.10 \
  --output-dir /ruta/evidencia/build-NNN --app-id com.example.adjoe_protections_example \
  --enable-armv7 --check-aab
```

- Ejecuta `flutter clean`/`pub get`, reemplaza Maven local y escribe en `build/` del ejemplo: no correr en paralelo sobre el mismo checkout; copiar APK/AAB a la evidencia al terminar.
- `--app-id` solo etiqueta la evidencia. `--allow-unavailable-armv7` acepta explícitamente ARMv7 sin integridad (cobertura parcial).
- Requiere `example/android/gradlew`, que Flutter genera: si falta, `flutter build apk --config-only` en el ejemplo.
- La variante del AAR (release) y la de la app consumidora se registran por separado; una app debug puede consumir un AAR release con referencias.

## Flujo B: actualizar CA y pins

1. Preparar política con versión creciente, vigencia, CA y pins actual + siguiente para aliases/hosts del build.
2. Firmar con `create_signed_policy.py` en un entorno seguro.
3. Publicar el sobre en el endpoint. El SDK lo valida y prueba los pins recibidos antes de guardarlo ([03](03-pinning-y-politica-remota.md)).
4. Monitorear aceptación (`POLICY_PINS_UNVERIFIED` indica política que no coincide con el servidor) antes de retirar pins o CA.

Pendiente: automatizar control de versión distribuida y solapamiento, y definir recuperación ante política vencida.

## Flujo C: verificar el artefacto de la app

Siempre con el APK/AAB y las referencias **del mismo build**:

```sh
python3 tools/build/verify_adjoe_apk.py APK --variant release \
  --manifest tools/build/manifests/adjoe-integrity-reference-v1.json --reference-dir REF/references/generated/release
python3 tools/build/verify_armv7_references.py APK --variant release \
  --reference-dir REF/references-armv7/generated/release
python3 tools/build/verify_adjoe_aab.py AAB --variant release \
  --manifest tools/build/manifests/adjoe-integrity-reference-v1.json \
  --reference-dir REF/references/generated/release --armv7-reference-dir REF/references-armv7/generated/release
python3 tools/build/verify_adjoe_splits.py APK_ARMV7 APK_ARM64 --variant release \
  --manifest tools/build/manifests/adjoe-integrity-reference-v1.json \
  --reference-dir REF/references/generated/release --armv7-reference-dir REF/references-armv7/generated/release
```

Conjuntos derivados de AAB (bundletool 1.18.3), solo ARM64:

- `verify_adjoe_apks.py`: miembros explícitos de un `.apks` → firma, firmante único esperado, paquete, `versionCode`, splits requeridos y referencias.
- `verify_adjoe_device_apks.py`: selección por perfil (`bundletool get-device-spec`) y comparación con el AAB.
- `verify_adjoe_delivery.py`: `build-apks` temporal y varios perfiles; reporte solo si todos pasan. `--debug-signing` o keystore con contraseñas en archivos.

Límites: estos scripts no validan la firma del AAB, no seleccionan todos los conjuntos posibles, no cubren ARMv7 en conjuntos de entrega y no demuestran lo que entrega Google Play. La presencia del digest en el verificador no demuestra que todas las referencias estén compiladas.

## Prueba de distribución con Google Play

No ejecutada. El ejemplo (`com.example…`, firma debug, `integration_test` en release) **no es apto para subir**: preparar una variante propia.

1. Construir y verificar el AAB final por ABI; conservar AAB, versión del SDK, `applicationId`, `versionCode`, referencias, manifiestos y hashes (sin claves privadas).
2. En Play Console obtener la huella SHA-256 del **certificado de firma de la aplicación** (puede diferir de la clave de subida) y considerar rotaciones.
3. Publicar manualmente en una pista interna; instalar desde Play y registrar modelo, Android, versión y ABI efectiva.
4. Obtener los APK realmente entregados (explorador de bundles o copias autorizadas; `pm path` solo lista rutas).
5. Verificar con `verify_adjoe_install_set.py` usando la huella de Play obtenida de forma independiente y todos los splits requeridos. ARMv7 aún no está cubierto por este flujo.
6. Ejecutar integridad, gate y actualización en la app instalada desde Play y registrar por perfil, ABI y firma.
