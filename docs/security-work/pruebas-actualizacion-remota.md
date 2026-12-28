# Escenarios de prueba de actualización remota

**Estado:** laboratorio. Una respuesta publicada en `/security/pins` no se considera confiable hasta verificar cadena, hostname, pin, firma y contenido. La clave de laboratorio y el pin de respaldo ficticio no son aptos para distribución.

| Escenario | Preparación | Resultado esperado | Evidencia |
|---|---|---|---|
| Respuesta sin firma | Respuesta inicial `laboratory-endpoint-only` | `SIGNATURE_INVALID` | Android ARM64: pasó tras reiniciar el AVD con DNS explícito. |
| Política válida v2 | Publicar `valid-v2.json` | actualización `OK`, alias `PAYMENTS_API` `OK` | Android ARM64: pasó contra el servidor real. |
| Reintento idéntico | Mantener v2 | `OK`, sin conflicto de versión | Android ARM64: pasó contra el servidor real. |
| Firma alterada | Publicar `bad-signature.json` con v2 guardada | `SIGNATURE_INVALID`; v2 guardada sigue válida | Android ARM64: pasó contra servidor real; la v2 se preparó mediante ADB en el almacenamiento de la app y se revalidó antes y después. |
| Versión anterior | Publicar `older-v1.json` después de guardar v2 | `VERSION_ROLLBACK_OR_CONFLICT`; v2 se conserva | Android ARM64: pasó contra servidor real; v2 preparada mediante ADB y revalidada antes y después. |
| Política vencida | Publicar `expired-v3.json` | `POLICY_INVALID`; v2 se conserva | Android ARM64: pasó contra el endpoint real. Se sembró `valid-v2.json` en `no_backup/signed-policy.json`; la v2 verificó `OK` antes y después del rechazo. SHA-256 servido: `2775f4f8b8eb6bed5f4890ef52d9fb95c9eb3fc2071d8439d55ba18333eb44ab`. |
| Gate al arrancar con pin incorrecto | Sembrar el sobre v3 firmado de laboratorio con dos pins que no coinciden con el certificado del endpoint | Cerrar la tarea; no mostrar acciones de la app | Android ARM64: pasó. `topResumedActivity` volvió al launcher; no hubo excepción fatal. Fixture temporal `/private/tmp/adjoe-step6-wrong-pin-v3.json`. |
| Gate al arrancar con endpoint válido | Limpiar datos del ejemplo y abrir con v2 válida publicada | Dejar la app abierta y guardar la política | Android ARM64: pasó. `MainActivity` quedó como `topResumedActivity` y `no_backup/signed-policy.json` apareció con el sobre v2 de 1960 bytes. |
| Reinicio de proceso | Cerrar y volver a abrir sin borrar datos | Firma y vigencia se vuelven a comprobar | Host: procesos separados. Android ARMv7 (V510B, Android 12): `force-stop` y reapertura dieron `ALLOWED` e integridad `MATCH`; política guardada intacta. |
| Peticiones simultáneas | Enviar versiones crecientes en paralelo | Permanece la versión mayor aceptada | Prueba de siete procesos en host. |
| Red sin conexión | Desconectar red durante descarga | `NETWORK_ERROR`; no sobrescribir archivo | Android ARMv7 (V510B): Wi-Fi desactivado, `ERROR/NETWORK_ERROR` y archivo sin cambios. El gate cerró la app (en ejecución y en frío) porque la verificación TLS en vivo también falla. |
| Recuperación tras pins incorrectos | Guardar `wrong-pin-v3.json` firmada y luego publicar `valid-v4.json` | Recuperación sin borrar datos | Android ARMv7 (V510B): **no se recupera**; la descarga usa los pins de la v3 guardada. Solo tras borrar datos se aceptó la v4. **Mitigado** con la comprobación previa al guardado: `wrong-pin-v5.json` → `POLICY_PINS_UNVERIFIED`, v4 conservada, app `ALLOWED`; `valid-v5.json` → `OK`. |

Los cuatro archivos de prueba están en `/private/tmp/adjoe-step5-fixtures/` en el Mac. `valid-v2.json` es idéntico a `/private/tmp/adjoe-signed-v2.json`. Todos son públicos; la clave privada de laboratorio permanece fuera de esos archivos. Para una prueba de secuencia debe conservarse el mismo almacenamiento de la app; reinstalarla o ejecutar pruebas que la desinstalen puede borrarlo y anular el ensayo de retroceso.

La prueba Flutter `packages/adjoe_protections/example/integration_test/remote_policy_live_test.dart` comprueba la descarga y, para una política válida, su uso por alias y repetición idéntica. `LAB_EXPECT_REASON=SIGNATURE_INVALID` permite comprobar el rechazo de la respuesta no firmada. `remote_policy_seeded_rejection_test.dart` comprueba rechazos contra una v2 válida sembrada previamente y verifica el alias antes/después. La prueba no ejecuta por sí sola el cambio de archivos en el servidor ni demuestra retención tras reinstalar la app.

La prueba `remote_policy_sequence_test.dart` mantiene la misma app abierta para ensayar consecutivamente los tres rechazos. Primero debe estar publicado `valid-v2.json`; al mostrar cada línea `WAITING_FOR_SERVER_FILE`, el operador publica el archivo indicado en `data/pins.json`. La prueba espera hasta cuatro minutos por etapa y comprueba que el alias sigue funcionando con la versión anterior. Restaurar `valid-v2.json` al terminar. El comando se ejecuta desde `packages/adjoe_protections/example`:

```sh
flutter test integration_test/remote_policy_sequence_test.dart -d emulator-5554
```

**Repetición ARMv7 (28/12/2026):** en el V510B (Android 12, solo 32 bits) se repitió la matriz con un par Ed25519 nuevo y fixtures regenerados en `~/adjoe-lab/fixtures/` de la Mac de pruebas; resultados de firma alterada, versión anterior, vencida, sin firma, reintento idéntico y gate con pin incorrecto iguales a ARM64. Detalle en [pruebas ARMv7](pruebas-armv7.md). El servidor quedó sirviendo `valid-v4.json`; los APK compilados con la clave anterior ya no aceptan sus políticas.
