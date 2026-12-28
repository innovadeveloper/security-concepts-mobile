# Prueba de distribución con Google Play

Esta guía prepara una prueba futura con la app de ejemplo o una app autorizada en un canal interno de Play. No publica ni cambia ninguna app en Play Console. La firma de laboratorio que usa bundletool localmente es diferente de la firma de distribución que podría aplicar Play App Signing.

## Preparar evidencia antes de publicar

1. Construir el AAR de la configuración, integrar la app y construir su AAB release. Conservar el AAB exacto subido, la versión del SDK, el `applicationId`, `versionCode`, las referencias por ABI y sus manifiestos, el certificado de firma esperado y los hashes. No subir claves privadas a este repositorio.
2. Ejecutar las verificaciones del AAB y registrar el resultado y las ABI que realmente disponen de referencias. `--allow-unavailable-armv7` permite una evaluación parcial; no significa que ARMv7 esté protegido.
3. En Play Console, consultar la huella SHA-256 del **certificado de firma de la aplicación**, así como cualquier rotación aplicable al dispositivo. La clave de subida del AAB puede ser distinta de la clave con la que Play firma los APK entregados.
4. Publicar en un canal de prueba interna según el procedimiento del equipo y esperar a que Play procese el AAB. Esta publicación se realiza manualmente cuando corresponda.

## Recuperar y comprobar el conjunto que entrega Play

En Play Console, usar el explorador de bundles/versiones para descargar los APK específicos del dispositivo y conservar el conjunto completo que ofrece Play para esa versión. Como alternativa, tras instalar desde Play en el dispositivo de prueba se pueden consultar las rutas con:

```sh
adb -s SERIAL shell pm path NOMBRE.PAQUETE
```

Esa orden solo lista rutas. Para analizarlas en el Mac se necesitan copias autorizadas de los APK o la descarga desde Play Console; no asumir que todas las rutas serán legibles en cualquier dispositivo. No sustituir estos archivos por APK generados localmente si la prueba pretende comprobar la distribución real de Play.

Desde la raíz del proyecto, con todos los APK seleccionados para ese dispositivo y usando valores reales:

```sh
python3 tools/build/verify_adjoe_install_set.py \
  /ruta/apks/base.apk /ruta/apks/split_config.arm64_v8a.apk \
  --aapt "$ANDROID_HOME/build-tools/36.0.0/aapt" \
  --apksigner "$ANDROID_HOME/build-tools/36.0.0/apksigner" \
  --package NOMBRE.PAQUETE --version-code VERSION_CODE \
  --signer-sha256 HUELLA_FIRMA_PLAY_64_HEX \
  --variant release \
  --manifest tools/build/manifests/adjoe-integrity-reference-v1.json \
  --reference-dir /ruta/evidencia/references/generated/release \
  --required-split config.arm64_v8a
```

Añadir como argumentos los otros APK requeridos de idioma, densidad y módulos. La huella debe proceder de Play Console o de una fuente de confianza independiente, no del APK que se pretende validar. El comando exige base, paquete, versión y un único firmante esperado para cada APK; compara las bibliotecas ARM64 con referencias conservadas. No determina por sí mismo todos los splits necesarios ni valida perfiles o rotaciones de firma con varios firmantes. Si cambia la configuración de firma para Android más reciente o se usan módulos dinámicos, documentar y comprobar cada caso antes de adoptar este flujo.

Si Play Console entrega un archivo `.apks` compatible con bundletool, se puede usar `tools/build/verify_adjoe_device_apks.py` con el AAB original y el perfil obtenido mediante `bundletool get-device-spec`. Los ejemplos de parámetros están en [pipeline-sdk.md](pipeline-sdk.md). Verificar también que los miembros seleccionados corresponden al conjunto realmente instalado desde Play: la selección local de bundletool es una simulación, no prueba por sí sola de entrega desde Play.

## Prueba en dispositivo

1. Registrar modelo, versión Android, ABI admitidas y tamaño de página, sin publicar identificadores personales del dispositivo.
2. Confirmar instalación desde el canal interno y verificar la versión instalada.
3. Abrir la app y ejecutar los checks de integridad. Registrar por separado función, segmento, GOT, error y duración; comprobar también el gate TLS y la actualización firmada cuando aplique.
4. Contrastar los APK recuperados con las referencias del build y el certificado Play esperado. Guardar los hashes y resultados, sin datos de sesión ni claves privadas.
5. Repetir por perfil, ABI, actualización y rotación de firma que se quiera soportar. El A16 ya demostró un caso local ARM64 con firma debug; todavía no ha demostrado distribución de Play ni ejecución ARMv7.

Un resultado `MATCH` describe las regiones observadas en ese instante; no acredita frente al backend que el proceso no esté instrumentado. La verificación actual aún no demuestra que todos los headers esperados estén incorporados en el verificador. ARMv7 tiene una implementación experimental, pero este flujo de verificación de splits sigue limitado a ARM64 y ARMv7 no está validado para producción.
