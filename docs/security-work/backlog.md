# Backlog propuesto: biblioteca de seguridad Android y Flutter

**Estado: pendiente de aprobación.** Este documento propone trabajo; no implica que esté implementado ni autoriza por sí solo despliegues. Diseño de partida: [security-library.md](../security-library.md). Los resultados F06–F10 son evidencia de laboratorio, no certificación para producción.

## Objetivo y alcance

Construir un SDK reutilizable con biblioteca de señales `libadjoe_protection.so`, verificador `libintegrity.so`, fachada Android y adaptador Flutter. Debe exponer resultados por señal para que APIs sensibles apliquen políticas de riesgo. El nombre es provisional; antes de distribuir, revisar conflictos y usar un namespace bajo dominio propio. La v1 no integra Play Integrity ni modifica WSO2; el login previsto usa Authorization Code + PKCE por separado.

Cada fase se cierra con evidencia y revisión. El orden prioriza un piloto observable antes de bloquear usuarios. Las estimaciones y el calendario quedan pendientes hasta conocer las aplicaciones consumidoras y el backend.

## Fase 0 — Contrato y decisiones

- [ ] **SW-001:** Inventariar apps consumidoras, operaciones sensibles, distribución, versiones Android, ABIs, flavors y dispositivos físicos disponibles. Definir el backend y alcance de sus cambios.
    > Apps consumidoras : app de pagos con QR online q utiliza una apirest por https tokenizada y envío de mensajes mqtt para eventos, además apps q muestran ubicación de buses en el mapa y se conecta esta app por websocket/socket/mqtt para consultar y recibir datos, endpoints https de consulta de movimientos de usuarios.. Esas operaciones son las más comunes y sensibles q buscaré proteger de mitm con pinning certificate y dificultarle a los atacantes el uso de frida en mi app. Se distribuye por medio de google play, versiones de android superior a 10 en adelante, ABIs ARMv7 y ARMv8, flavors desarrollo_oficina, dispositivos android y iphone con android 13 en adelante (algunos modelos cuentan con root + google play + frida server original y parchado + magisk su y sus mòdulos) + emulador rooteado (listos para poder usarlos como verificadores de nuestra futura librería de integridad). El backend actual con el q empezarè una webapi https creada con java + springboot y una webapi socket o websocket q envìa informaciòn de coordenadas de buses q ya lo vienen usando en otras apps usuarios maliciosos...
- [ ] **SW-002:** Fijar nombre, namespace, versión mínima Android, política de compatibilidad y riesgos de colisión con bibliotecas de terceros.
    > nombre de librerìa : adjoe, namespace sugerido : io.adjoe.protection o io.adjoe.protections, versiòn mìnima de android 10 u 11...

### Revisión de SW-001 y SW-002

**SW-001 — Inventario suficientemente orientado para diseñar, con datos pendientes para la integración.** Se consideran como consumidoras la app Flutter de pagos QR y las apps de ubicación de buses y movimientos; distribución por Google Play; backend Java/Spring Boot con HTTPS y servicio de coordenadas por socket/WebSocket; uso de MQTT para eventos. Se busca protección de tráfico y resiliencia frente a instrumentación. El alcance Android objetivo incluye `armeabi-v7a` (ARMv7) y `arm64-v8a` (ARMv8); el laboratorio existente solo ha validado ARM64, así que ARMv7 requiere referencias y pruebas propias. Se dispone de emulador con root y dispositivos de prueba Android, incluidos algunos con Magisk y Frida; los modelos y versiones exactas se registrarán en la matriz antes del piloto. `desarrollo_oficina` es un flavor mencionado; también se debe determinar el flavor/variante de producción.

Pendiente antes de integrar: identificar la primera app y operación para el piloto (por ejemplo, consulta de movimientos o pago QR); especificar el cliente y protocolo concreto para cada canal (HTTPS, WSS/socket seguro, MQTT/TLS), quién mantiene cada backend y dónde se implementarán autorización, desafíos y validación; confirmar flavors y versiones de distribución; registrar modelos físicos y versiones disponibles. El backend de ubicación ya tiene usuarios maliciosos: priorizar autenticación/autorización y controles en servidor, además de TLS, sin asumir que el SDK identifica al cliente con certeza. Estas decisiones no impiden avanzar con SW-003/SW-004 y el diseño del SDK.

El SDK propuesto aquí es Android. Se mencionaron iPhone entre los dispositivos disponibles, pero un iPhone ejecuta iOS: si se pretende proteger iOS también, necesita un SDK y pruebas propios; confirmar ese alcance más adelante. No asumir que Frida/root en Android implica contar con jailbreak o entorno equivalente en iOS.

**SW-002 — Nombre acordado para el prototipo; compatibilidad aún por cerrar.** Se usará `adjoe` como nombre interno y `libadjoe_protection.so` como nombre propuesto en el diseño. `io.adjoe.protection` o `io.adjoe.protections` son preferencias de namespace, pero coinciden o se parecen al espacio de nombres de un tercero. Para evitar colisiones y atribución incorrecta en un SDK compartido, se recomienda un namespace bajo un dominio controlado por el propietario (por ejemplo, `com.tuempresa.adjoe.protection`); el namespace definitivo queda pendiente de confirmar. No se ha comprobado disponibilidad de nombres ni integración con SDKs de terceros.

Android 10 corresponde a API 29 y Android 11 a API 30. La información recibida menciona “superior a 10” y también “10 u 11”, por lo que el `minSdk` definitivo sigue abierto: usar API 30 como hipótesis de planificación hasta que se confirme, sin fijarlo en código. Android 13+ describe los equipos de prueba disponibles, no demuestra compatibilidad con Android 11 o 12. Se necesitan pruebas en versiones soportadas y definir política de versiones, actualización binaria y ABIs antes de distribuir.

**Estado:** mantener ambos ítems abiertos por los puntos anteriores; el inventario y nombre ya recibidos permiten continuar con el diseño de contratos. Para cerrar SW-001 hacen falta confirmar protocolos concretos y detalles de integración; para cerrar SW-002, `minSdk` y política de compatibilidad acordados. Las decisiones posteriores sobre piloto y namespace constan a continuación.

**Actualización del piloto:** el usuario eligió BeexAPP y la API de pagos Java/Spring Boot, mantenida por él. El primer flujo comprende creación de venta por HTTPS, notificaciones MQTT a BeexAPP y MposApp, y confirmación de venta por MposApp. El diseño concreto está en [piloto-pagos.md](piloto-pagos.md). Siguen por confirmar el protocolo de transporte MQTT/TLS, los clientes, autenticación y ACL del broker, la identidad del consumidor MposApp y la variante de producción. La elección del piloto permite avanzar en contratos sin esperar esos detalles.

**Decisión posterior:** namespace Kotlin/Android del SDK `io.adjoe.protections`, elegido por el usuario. Este es distinto de `io.adjoe.protection`, pero esa diferencia no garantiza ausencia de conflictos con otros paquetes o nombres nativos. Es independiente del `applicationId` de BeexAPP. El piloto implementará cambios en BeexAPP y su backend; MposApp es un sistema propietario externo y no integrará el SDK como parte de este trabajo. Se mantiene pendiente definir `minSdk` y la política de compatibilidad de SW-002.

**Decisión de compatibilidad:** Android 10 (API 29) es el mínimo aprobado. La compatibilidad efectiva con Android 10 y con cada ABI se demostrará en pruebas; sigue pendiente completar la política de versiones y matriz de dispositivos.
- [ ] **SW-003:** Definir contratos de Kotlin, Dart y ABI C: inicialización, checks, liberación, concurrencia, errores, límites y evolución por versión.
- [ ] **SW-004:** Formalizar estados `DETECTED`/`CLEAR`/`ERROR`/`UNAVAILABLE` y `MATCH`/`MISMATCH`/`ERROR`/`UNAVAILABLE`, observabilidad, razones, confianza cualitativa y privacidad.
- [ ] **SW-005:** Definir política inicial de respuesta, retención de eventos, soporte y alcance de las pruebas autorizadas.

**SW-003 y SW-004:** [contrato-v1.md](contrato-v1.md) aprobado por el usuario como diseño inicial. Los ítems permanecen abiertos para cerrar los detalles de compatibilidad y criterios señalados en el contrato; la implementación aún no ha comenzado.

**SW-005:** [política inicial](politica-piloto.md) aprobada por el usuario. El ítem permanece abierto hasta definir retención, responsables, soporte y umbrales antes de activar restricciones en producción.

**Aceptación:** contratos revisables y decisiones documentadas; sin porcentajes de confianza inventados ni suposición de que un `CLEAR` prueba ausencia de amenazas.

## Fase 1 — Estructura distribuible

Plan de implementación preparado en [fase-1-estructura.md](fase-1-estructura.md); el `minSdk` definitivo sigue pendiente.

- [ ] **SW-101:** Crear módulo Android reutilizable/AAR con fachada Kotlin y `libadjoe_protection.so` por ABI acordada.
- [ ] **SW-102:** Crear plugin Flutter que adapte la misma fachada, con ejemplo de inicialización y cierre.
- [ ] **SW-103:** Crear consumidor Android nativo mínimo para comprobar la portabilidad sin depender de Dart.
- [ ] **SW-104:** Definir versionado, empaquetado, símbolos públicos, errores de carga y detección de colisiones de nombres.

**Depende de:** fase 0. **Aceptación:** ambos consumidores inicializan, reciben estados de disponibilidad y cierran el SDK en variantes y ABI acordadas. Sin enviar datos ni bloquear operaciones.

## Fase 2 — Señales de entorno

- [ ] **SW-201:** Identidad de paquete, versión y firmante observado mediante APIs Android; contemplar rotación de firma y variantes.
- [ ] **SW-202:** Indicadores básicos y separados de root: artefactos `su`, propiedades y gestores visibles, respetando permisos y visibilidad Android.
- [ ] **SW-203:** Señales de módulos conocidos y estado de depuración accesible; reportar motivo y observabilidad individual.
- [ ] **SW-204:** Señales de VPN y proxy configurado, tratadas como contexto de red y no como prueba de ataque.
- [ ] **SW-205:** Emulador como conjunto de indicadores, con configuración para QA y resultados sin identificación concluyente.
- [ ] **SW-206:** Registrar catálogo de reglas y confianza inicial en servidor, incluidas causas conocidas de falsos positivos; medir por dispositivo/versión con datos minimizados.

**Depende de:** fase 1. **Aceptación:** cada check tiene estados y razones documentados; fallos de lectura no aparecen como `CLEAR`. Pruebas en emulador y dispositivos disponibles; modo observación sin bloqueo automático.

## Fase 3 — Integridad y referencias

- [ ] **SW-301:** Desacoplar F06–F08 de `libtarget.so`, parametrizando objetivo, rangos y GOT mediante contrato versionado.
- [ ] **SW-302:** Aplicar verificaciones a regiones elegidas de `libadjoe_protection.so`; separar resultado de función, segmento y referencia. Documentar cobertura, relocaciones y límites de lectura.
- [ ] **SW-303:** Generar manifiestos por app, variante, build y ABI desde el ELF del artefacto final; validar rangos y metadatos.
- [ ] **SW-304:** Añadir comprobación en CI del ELF finalmente empaquetado, con fallo ante referencias ausentes o incompatibles; contemplar APK y splits de AAB.
- [ ] **SW-305:** Definir observaciones separadas de identidad de archivo, hash de ELF y certificado de firma. No tratar un hash o manifiesto local como prueba de autenticidad.

**Depende de:** fases 0 y 1. **Aceptación:** pruebas autorizadas muestran `MATCH`, alteración cubierta, restauración e incompatibilidad de referencia en debug/release y ABI acordadas. Una diferencia fuera de cobertura y una alteración del propio verificador se documentan como límites.

## Fase 4 — Ciclo de vida y operaciones

- [ ] **SW-401:** Ejecutar controles tras cargar bibliotecas, al reanudar y antes de operaciones sensibles; exponer edad de resultado y motivo.
- [ ] **SW-402:** Periodicidad configurable en primer plano; piloto inicial de 30 s sujeto a medición. Suspender o reducir en segundo plano y comprobar al volver.
- [ ] **SW-403:** Evitar solapamientos, definir timeouts y cancelación, sin afirmar que un timeout detiene una llamada nativa síncrona.
- [ ] **SW-404:** Medir latencia, CPU, batería y falsos positivos en dispositivos físicos; evaluar hooks antes del primer check, durante uso y transitorios.

**Depende de:** fases 2 y 3. **Aceptación:** ninguna operación sensible reutiliza un resultado antiguo cuando requiere uno nuevo; `ERROR` se conserva; documentar ventanas y resultados medidos sin prometer detección continua.

## Fase 5 — Backend y respuesta por riesgo

- [ ] **SW-501:** Definir API de desafío ligado a sesión y operación, expiración, consumo atómico y protección de repetición. Validar token, audiencia, scopes y autorización de negocio.
- [ ] **SW-502:** Definir reporte versionado y límites de tamaño; el servidor trata todas las señales locales y su frescura declarada como datos no confiables.
- [ ] **SW-503:** Implementar política en modo observación: reglas versionadas, correlación de señales dependientes y decisiones `ALLOW`, `STEP_UP`, `DENY` o `RETRY`.
- [ ] **SW-504:** Registrar IP observada en servidor, hora, resultado y versión mínimos; aceptar cabeceras de IP solo desde proxies confiables. Definir retención y acceso.
- [ ] **SW-505:** Diseñar límites temporales por sesión/IP para actividad repetida; contemplar IP compartida, expiración, excepciones y canal de reclamo. Bloqueos permanentes requieren revisión de política.

**Depende de:** contratos de fase 0 y disponibilidad del backend; puede diseñarse en paralelo con fases 2–4. **Aceptación:** desafío vencido/reutilizado se rechaza; `MATCH` no es única autorización; simulación de reporte falso demuestra que desafío y TLS no prueban ejecución honesta de checks.

## Fase 6 — Red y TLS

- [ ] **SW-601:** Inventariar clientes Dart, Android, WebView y plugins; documentar qué stack ejecuta cada conexión.
- [ ] **SW-602:** Definir política release de CAs, hostname, TLS y cleartext; separar configuraciones de debug.
- [ ] **SW-603:** Evaluar pinning por stack solo donde aplique, con pins de respaldo, rotación, caducidad, monitoreo y recuperación.
- [ ] **SW-604:** Ensayar proxy y CA de laboratorio, VPN legítima, fallos de certificado y rotación. Evitar transmitir inventarios de certificados por defecto.

**Depende de:** inventario de fase 0 y aplicaciones consumidoras. **Aceptación:** evidencias por conexión cubierta y plan de rotación; el SDK no afirma aplicar pinning a clientes ajenos automáticamente.

## Fase 7 — Piloto y entrega

- [ ] **SW-701:** Integrar SDK en una app Flutter y una app Android nativa; documentar configuración y actualización por variante/ABI.
- [ ] **SW-702:** Ejecutar matriz de dispositivos reales, root, emulador, red, instrumentación autorizada, errores y falsos positivos; registrar costos y limitaciones.
- [ ] **SW-703:** Publicar guía de integración, contrato, política de datos y procedimiento de soporte; evaluar el paso de observación a restricciones graduales.
- [ ] **SW-704:** Revisar artefactos de release, procedencia de referencias y proceso de actualización/rollback del SDK.

**Depende de:** fases 1–6 según alcance del piloto. **Aceptación:** matriz y riesgos revisados, mecanismos de recuperación y métricas acordadas; ninguna promesa de impedir toda instrumentación.

## Pendiente para versiones posteriores

Play Integrity o atestación externa; verificaciones adicionales de hilos, mapas ejecutables, puertos y descriptores una vez medidas; automatización ampliada para múltiples apps; y nuevas políticas ante abuso. Cualquier señal nueva necesita evaluación de visibilidad, privacidad y falsos positivos antes de causar bloqueos.
