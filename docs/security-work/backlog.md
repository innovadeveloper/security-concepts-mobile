# Backlog: biblioteca de seguridad Android y Flutter

`[ ]` pendiente · `[~]` en curso/parcial · `[x]` completado en el alcance indicado. Los resultados son evidencia de laboratorio ([07](07-evidencias.md)), no certificación. Índice general en [README](README.md); diseño de partida en [security-library.md](../security-library.md).

## Fase 0 — Contrato y decisiones ([01](01-alcance-y-piloto.md), [02](02-contrato-y-reglas.md))

- [~] **SW-001** Inventario de apps, operaciones, distribución, ABIs y dispositivos. Piloto: BeexAPP + BeexPaymentWebApi. *Falta:* protocolo y cliente por canal (HTTPS, WSS, MQTT/TLS), ACL del broker, variante de producción.
- [~] **SW-002** Nombre `adjoe`, namespace `io.adjoe.protections`, mínimo Android 7.0 (API 24; antes API 29). *Falta:* política de versiones, matriz de dispositivos y **prueba real en Android 10**.
- [~] **SW-003** Contratos Kotlin/Dart/C. Diseño aprobado; implementación parcial (sin motivo, plazo, `requestId` ni ABI C pública).
- [~] **SW-004** Estados y razones implementados con observabilidad por check. *Falta:* `observedAtMonotonicMs` y cierre de criterios del contrato.
- [~] **SW-005** Política del piloto aprobada. *Falta:* retención, responsables, soporte, umbrales.

## Fase 1 — Estructura distribuible ([01](01-alcance-y-piloto.md), [05](05-pipeline-y-distribucion.md))

- [~] **SW-101** AAR con fachada Kotlin y bibliotecas por ABI. Release consumido por ambos ejemplos; ejecutado en ARM64 y ARMv7 físicos. *Falta:* publicación versionada.
- [x] **SW-102** Plugin Flutter con ejemplo de inicialización y cierre.
- [x] **SW-103** Consumidor Android nativo mínimo.
- [~] **SW-104** Versionado, empaquetado y errores de carga. Maven local; Nexus elegido. *Falta:* configurar Nexus, símbolos públicos, colisiones.

## Fase 2 — Señales de entorno ([02](02-contrato-y-reglas.md), [07](07-evidencias.md))

- [~] **SW-201** `PACKAGE_IDENTITY`. *Falta:* rotación de firma y variantes.
- [~] **SW-202** `ROOT_SU_PATH`. Detección real con Magisk (A05); **evadida con DenyList** (confirmado 29/12: 0/4 paths con DenyList activa). Gap documentado en [07](07-evidencias.md). Ver SW-208.
- [~] **SW-203** `TRACER_PID` (detección real con `ptrace`) y `FRIDA_MODULE_MARKERS` (detecta frida-server; **evadida por hluda**). E3 documentado (Frida no deja trazador ptrace, esperado). E4 cubierto por SW-207.
- [~] **SW-204** VPN y proxy como contexto. Probado en AVD. *Falta:* proxy por red, split tunneling, equipos físicos con VPN.
- [~] **SW-205** `EMULATOR_BUILD_MARKERS`. AVD `DETECTED`; tres equipos físicos `CLEAR`. *Falta:* otros entornos virtuales y configuración QA.
- [~] **SW-206** Catálogo de reglas v1 ([02](02-contrato-y-reglas.md)). *Falta:* integrarlo al backend y medir falsos positivos.
- [x] **SW-207** `WRITABLE_EXEC_MAPPINGS` + `PRIVATE_EXEC_MEMFD` implementados en `build-004` (29/12). Detectan hluda, frida-server 17 y spawn mode. 0 falsos positivos en limpio (A05 ARM64). 11 tests unitarios pasan. Catálogo actualizado en [02](02-contrato-y-reglas.md). Evidencias en [07](07-evidencias.md).
- [ ] **SW-208** Indicadores de root que sobrevivan a DenyList, o atestación de servidor (Play Integrity / key attestation) para una versión posterior ([08 E2](08-siguiente-sesion-evasiones.md)).

## Fase 3 — Integridad, referencias y pinning ([03](03-pinning-y-politica-remota.md), [04](04-integridad.md))

- [~] **SW-301** F06–F08 parametrizados por manifiesto. *Falta:* segundo target/app, flavors, contrato distribuible.
- [x] **SW-302** F06/F07/F08 separados sobre `libadjoe_protection.so`. Alteración y restauración probadas en AVD ARM64, A05 ARMv7 y A05 ARM64.
- [~] **SW-303** Referencias desde el ELF final (ARM64; ARMv7 experimental validado en V510B y A05) con pipeline de dos etapas. *Falta:* multiapp/flavor, CI.
- [~] **SW-304** Cotejo de APK, AAB, splits y conjuntos bundletool (ARM64). *Falta:* CI, ARMv7 en conjuntos de entrega, firma Play, vínculo verificable de todas las referencias compiladas.
- [ ] **SW-305** Observaciones separadas de identidad de archivo, hash ELF y certificado.
- [~] **SW-306** Funciones nativas por JNI (`TRACER_PID` nativo). *Falta:* que el verificador proteja también TLS y política.
- [~] **SW-307** Cliente TLS nativo OpenSSL 3.5.10 con CA privada, hostname, SNI y pin SPKI. Probado en AVD y V510B. *Falta:* DNS en el test, plazo de `getaddrinfo`, variantes.
- [~] **SW-308** Política remota firmada Ed25519: almacenamiento atómico, anti-retroceso, **comprobación de pins antes de guardar** y gate de arranque con `startupGate.onNetworkError`. Matriz completa en AVD y V510B. *Falta:* rotación real de certificado y distribución operativa de claves.
- [~] **SW-309** CA por dominio compiladas desde el manifiesto. *Falta:* CI por variante, rotación de CA, protección del ELF por el verificador.
- [ ] **SW-310** Recuperación cuando la política guardada vence (hoy bloquea actualizaciones).
- [x] **SW-311** E5 demostrado (29/12): hook Frida sobre `integrity_compare_sha256` fuerza `MATCH` completo en la UI mientras `EXECUTABLE_SEGMENTS` debería ser `MISMATCH`. Confirma que resultados locales no son attestation. Ver [07 §Evasiones](07-evidencias.md). Próximo paso: SW-501 (desafío de sesión en backend).

## Fase 4 — Ciclo de vida

- [ ] **SW-401** Controles tras carga, al reanudar y antes de operaciones sensibles, con edad del resultado.
- [ ] **SW-402** Periodicidad configurable en primer plano (hipótesis 30 s, medir).
- [ ] **SW-403** Solapamientos, plazos y cancelación, sin afirmar que un plazo detiene una llamada nativa.
- [ ] **SW-404** Latencia, CPU, batería y falsos positivos en dispositivos físicos.

## Fase 5 — Backend y respuesta por riesgo

- [ ] **SW-501** Desafío ligado a sesión y operación, de un solo uso, con expiración.
- [ ] **SW-502** Reporte versionado con límites; señales tratadas como no confiables.
- [ ] **SW-503** Política en modo observación (`ALLOW`/`STEP_UP`/`DENY`/`RETRY`).
- [ ] **SW-504** Registro mínimo de IP, hora y resultado; cabeceras de IP solo desde proxies confiables; retención.
- [ ] **SW-505** Límites temporales por sesión/IP con excepciones y reclamo.

## Fase 6 — Red y TLS

- [ ] **SW-601** Inventario de clientes (Dart, OkHttp, WebView, MQTT, WebSocket) y qué stack usa cada conexión.
- [~] **SW-602** Política release de CA, hostname y cleartext ([03](03-pinning-y-politica-remota.md)).
- [~] **SW-603** Pinning por stack con respaldo, rotación y recuperación. Componente Kotlin interno probado en JVM; el nativo es el que usa el gate.
- [ ] **SW-604** Ensayos de proxy/CA de laboratorio, VPN legítima, fallos de certificado y rotación.

## Fase 7 — Piloto y entrega

- [ ] **SW-701** Integrar en BeexAPP y una app nativa.
- [ ] **SW-702** Matriz de dispositivos, root, emulador, red, instrumentación y falsos positivos (avance en [07](07-evidencias.md)).
- [ ] **SW-703** Guía de integración, política de datos y soporte.
- [ ] **SW-704** Revisión de artefactos, procedencia de referencias y rollback.

## Para versiones posteriores

Play Integrity o atestación externa; verificaciones de hilos, puertos y descriptores una vez medidas; automatización multiapp; nuevas políticas ante abuso. Toda señal nueva necesita evaluación de visibilidad, privacidad y falsos positivos antes de bloquear.
