# Diseño inicial: biblioteca de seguridad para Flutter y Android

## Nombre y arquitectura propuesta

Nombre interno: **adjoe protection**, biblioteca propuesta `libadjoe_protection.so` y namespace Kotlin/Android elegido `io.adjoe.protections`. Este componente es propio y no es el SDK de adjoe. Revisar conflictos de clases y bibliotecas al empaquetar; el namespace es independiente del `applicationId` de la app consumidora. El nombre no es un control de seguridad: los símbolos y el comportamiento siguen siendo observables.

```text
Flutter app ──► plugin Dart ──► API Kotlin ──► JNI ──► libadjoe_protection.so
Android nativa ──────────────► API Kotlin ──► JNI ──► libadjoe_protection.so
                                      │                        │
                                      └──► APIs Android       └──► señales nativas
                                      │
                                      └──► libintegrity.so: verifica objetivos configurados
```

El AAR Android incluye la fachada Kotlin y las bibliotecas por ABI. El plugin Flutter es un adaptador sobre esa fachada: serializa resultados y observa el ciclo de vida de Flutter. Una app Android nativa consume el AAR directamente y conecta sus propios eventos de ciclo de vida. La portabilidad entre ambas depende de que la lógica de seguridad, configuración y contratos permanezcan fuera de Dart; la UI, el manejo de lifecycle y el empaquetado de cada app sí requieren integración específica.

La fachada Kotlin expone `initialize(config)`, `collectSignals(reason)` y `verifyIntegrity(reason)` mediante llamadas asíncronas, más `close()`. Kotlin consulta PackageManager, conectividad y demás APIs Android disponibles; C/C++ realiza lecturas de proceso y comprobaciones para las cuales se justifique código nativo. `libintegrity.so` recibe un manifiesto específico de la biblioteca objetivo y devuelve comprobaciones de función, segmentos y referencias separadas. No hay dependencia circular de inicialización; si el objetivo aún no cargó o falla la referencia se devuelve `UNAVAILABLE` o `ERROR`, no éxito.

### Catálogo de funciones v1

| Grupo | Responsable inicial | Ejemplo de salida | Prioridad |
| --- | --- | --- | --- |
| Identidad de paquete y firmante observado | Kotlin / PackageManager | paquete, versión y coincidencia con configuración | Alta |
| Root básico | Nativo y Kotlin según visibilidad | indicadores separados de `su`, propiedades o gestores visibles | Alta |
| Módulos y debugger | Nativo | marcador observado o estado de trazado | Alta, modo observación |
| VPN y proxy configurado | Kotlin / conectividad | transporte o proxy observado | Alta, contexto sin bloqueo automático |
| Integridad de función, segmento y GOT | `libintegrity.so` | resultado por rango/entrada configurada | Alta; adaptar F06–F08 al nuevo objetivo |
| Hilos, memoria anónima y puertos | Nativo | indicador concreto y fuente | Posterior a medir compatibilidad |
| TLS y pinning rotativo | Cada cliente de red; SDK puede aportar configuración | versión de política y diagnóstico por stack | Diseño independiente; no garantizado por JNI |

### Confianza, observabilidad y falsos positivos

Cada hallazgo conserva `check_id`, `status`, `reason_code`, `source`, versión de regla, versión del SDK, fecha/duración y `observability` (`COMPLETE`, `PARTIAL`, `UNAVAILABLE`). El catálogo firmado o configurado en el servidor asigna una **confianza inicial cualitativa** a cada regla y una nota de falsos positivos; el cliente no decide esa confianza. `ERROR` y `UNAVAILABLE` no son indicadores negativos ni `CLEAR` es prueba de ausencia. Los resultados siguen siendo declaraciones falsificables del cliente, aunque se refieran a una regla de confianza alta.

| Hallazgo concreto | Confianza inicial como indicador | Ejemplos de causas alternativas o límites |
| --- | --- | --- |
| `MISMATCH` de rango con manifiesto compatible | Alta para **diferencia en rango**, no para atribución a Frida | Build equivocado, error de referencia o corrupción; confirmar compatibilidad. |
| Certificado firmante distinto al configurado, observado localmente | Alta para la diferencia observada | Rotación legítima, variante errónea o API interceptada; validar linaje y configuración. |
| `su` o gestor conocido visible | Media | Artefacto residual, ROM o entorno administrado; no demuestra privilegios activos. |
| Nombre conocido en mapas o hilos | Media | Coincidencia legítima o nombre falsificable; ausencia no descarta herramienta. |
| `TracerPid` distinto de cero | Media para rastreo observado | Depuración autorizada; no identifica Frida. |
| Puerto local conocido abierto | Baja | Servicio legítimo puede usar el puerto; no identifica proceso ni herramienta. |
| Mapeo anónimo ejecutable o página W+X | Baja | JIT y runtimes legítimos; permisos son temporales. |
| VPN o proxy configurado | Baja como indicador de ataque | VPN empresarial, accesibilidad y privacidad son usos legítimos. |
| Propiedades típicas de emulador | Media | Pruebas legítimas, dispositivos virtuales y propiedades modificables. |

Los niveles son hipótesis iniciales, no porcentajes ni probabilidad estadística. Registrar distribuciones de `CLEAR`, detecciones, errores y falsos positivos confirmados por fabricante, modelo y versión Android de forma minimizada. El backend aplica reglas versionadas y combina evidencia independiente, con control de duplicados: función y segmento sobre los mismos bytes están correlacionados y no deben sumar como dos pruebas independientes. La ausencia de señales no debe subir automáticamente una puntuación de confianza. Una IP observada en servidor puede apoyar limitación temporal ante eventos repetidos; nunca identifica por sí sola a una persona y puede ser compartida.

Ejemplo conceptual de resultado (datos proporcionados por cliente, no atestados):

```json
{"schemaVersion":1,"sdkVersion":"0.1.0","reason":"STARTUP",
 "signals":[{"checkId":"ROOT_SU_PATH","status":"DETECTED",
 "reasonCode":"ARTIFACT_PRESENT","source":"native_fs",
 "observability":"PARTIAL","durationMs":3}]}
```

### Pasos de implementación

1. Crear módulo Android reutilizable y plugin Flutter mínimo con configuración y modelos versionados; compilar por ABI sin recolectar datos aún.
2. Añadir identidad de paquete y conectividad desde Kotlin; conservar estados de disponibilidad y no bloquear en piloto.
3. Migrar una verificación nativa de root y módulos por vez, con límites de ejecución y catálogo de razones estable.
4. Generalizar F06–F08 para `libadjoe_protection.so`, generar manifiestos por app/variante/ABI y verificar el artefacto final en CI.
5. Incorporar política en backend, límites de frecuencia y telemetría minimizada; evaluar falsos positivos en Android físico y en app Android nativa consumidora.

**Estado:** propuesta; no implementada como SDK distribuible. El laboratorio demuestra verificaciones concretas de función, segmento y GOT; no demuestra que una app quede libre de instrumentación. Véanse [F06](fundamentals/F06.md), [F07](fundamentals/F07.md), [F08](fundamentals/F08.md) y [línea base](linea-base-integridad.md).

## Objetivo y componentes

El SDK entrega señales de riesgo y resultados de integridad para que una app Flutter y sus APIs protejan operaciones sensibles. En el primer diseño hay dos bibliotecas nativas con responsabilidades diferentes:

| Artefacto | Responsabilidad | Situación |
| --- | --- | --- |
| `libadjoe_protection.so` | Señales locales del entorno y funciones nativas seleccionadas del SDK. Puede crecer con checks de dispositivo y artefacto. | Propuesto; aún hay que seleccionar e implementar sus funciones. |
| `libintegrity.so` | Verifica regiones de código y referencias seleccionadas de un ELF objetivo usando manifiestos por artefacto. | El laboratorio ya tiene un prototipo acoplado a `libtarget.so`; requiere generalización. |

Son nombres de diseño. Cada aplicación mantiene su código de negocio y puede incorporar otras bibliotecas objetivo; no es necesario trasladar toda su lógica al SDK. Separar verificador y objetivo facilita comprobar el primero, pero ambas bibliotecas y sus resultados se pueden alterar en un dispositivo controlado por un atacante. El verificador, sus dependencias, la fachada Dart y la respuesta de la API también necesitan una estrategia de protección; no hay una raíz de confianza local automática.

Distribución propuesta: plugin Flutter con fachada Dart y paquete Android AAR; el AAR incluye bibliotecas por ABI, puente Kotlin/JNI cuando se requieran APIs Android y manifiestos por aplicación y variante. FFI sirve para funciones C acotadas; las APIs Android de conectividad, certificados y paquete pueden usar Kotlin. Separar archivos por responsabilidad sin crear un `.so` por check.

## Señales iniciales y prioridad

| Señal | Implementación propuesta | Resultado y límites |
| --- | --- | --- |
| Integridad en memoria | Reutilizar F06–F08 para función, segmento ejecutable y entradas GOT configuradas. | `MATCH`, `MISMATCH`, `ERROR` o `UNAVAILABLE`; cubre solo lo declarado en el manifiesto. |
| Identidad de artefacto | Obtener certificado firmante y versión por APIs Android; comparar con valores autorizados como señal local. | Un resultado enviado por el cliente puede falsificarse. Hash SHA-256 de ELF/APK no autentica una referencia local ni prueba que memoria esté intacta. Considerar APK splits. |
| Root | Evaluar indicadores accesibles de `su`, gestores conocidos, propiedades y montajes. | Heurística: root puede ocultarse; acceso restringido significa `UNAVAILABLE`, no ausencia. |
| Instrumentación | Inspeccionar indicadores accesibles de módulos, hilos, debugger, mapas y puertos conocidos como 27042. | Evidencia débil y falsos positivos; nombres y puertos cambian. No realizar un barrido de red amplio. |
| Emulador | Combinar propiedades y características del entorno. | Heurística, puede fallar o afectar entornos legítimos de prueba. |
| VPN / proxy | Consultar capacidades de la red y configuración de proxy por APIs Android. | Son señales de contexto; VPN y proxies corporativos pueden ser legítimos y no todo proxy es visible. |
| TLS y CA | Validar cadena y hostname en cada stack de red; definir CAs aceptadas y evaluar pinning con rotación. | Una CA instalada no prueba MITM; enumeración/visibilidad de certificados es limitada. No enviar inventarios de CA por defecto. |

Prioridad inicial: contrato y manifiesto, verificadores existentes, identidad de aplicación y señales root básicas; agregar las demás tras comprobar compatibilidad y falsos positivos. TLS es responsabilidad del cliente que crea la conexión: tener un `.so` que declara pinning no protege automáticamente Dart `HttpClient`, WebView, plugins Android ni el navegador del login. Cada stack debe configurar y probar su propia validación, con pins de respaldo y plan de rotación cuando corresponda. El SDK puede exponer configuración o diagnósticos, no garantizar por sí mismo que todas las conexiones usen pinning.

## Contrato del SDK v1

Operaciones conceptuales, aún sin ABI definitiva:

```text
initialize(config, manifest) -> InitResult
collectSignals(reason, deadline) -> SignalReport
verifyIntegrity(reason, targets, deadline) -> IntegrityReport
shutdown()
```

`config` identifica aplicación, versión, variante, ABI, checks habilitados y límites de ejecución. El manifiesto describe regiones y referencias de cada ELF concreto. `reason` admite `STARTUP`, `RESUME`, `SENSITIVE_OPERATION` y `PERIODIC`. El resultado contiene versión de esquema, identificador de manifiesto, hora monotónica, duración y una lista de resultados por check con identificador, estado y código de razón. Los checks de entorno usan `DETECTED`, `CLEAR`, `ERROR`, `UNAVAILABLE`; las comparaciones de integridad usan `MATCH`, `MISMATCH`, `ERROR`, `UNAVAILABLE`. `CLEAR` significa que el check no observó su indicador, no que el dispositivo sea confiable.

La ABI C final debe fijar tamaño y versión de estructuras, propiedad de memoria, límites, sincronización, reentrancia y manejo de errores. El wrapper Dart ejecutará llamadas largas en un worker y evitará solapar comprobaciones periódicas. Un timeout no garantiza detener una llamada C++ ya iniciada. El SDK devuelve observaciones; la política de acceso se define en el backend.

## Empaquetado y referencias

1. Compilar el objetivo para cada app, flavor, variante y ABI.
2. Extraer del artefacto empaquetado el ELF exacto y generar un manifiesto versionado con identidad de build, rutas, rangos y digests, y entradas GOT compatibles.
3. Incorporar el manifiesto al paquete verificador y recompilar. CI debe extraer el ELF del APK o split final y comprobar que aún coincide; fallar el build si falta o es incompatible.
4. Firmar y distribuir el artefacto final. Registrar procedencia, versión del SDK, herramientas, certificado y `manifest_id`; gestionar por separado debug y release.

Para AAB hay que comprobar los APK/splits que se entregan para cada ABI; no asumir que un único APK local representa todas las instalaciones. Si el empaquetado modifica el objetivo después de generar la referencia, regenerar y repetir la comprobación hasta obtener coincidencia. Un manifiesto incluido en la app es modificable junto con ella; una etiqueta o hash local no autentica el paquete.

## API sensible y autenticación

El login previsto utiliza Authorization Code + PKCE con navegador del sistema y cliente OIDC establecido. WSO2 IS autentica; no se plantea por ahora modificar su flujo para recibir señales locales. Cada API propia valida access token, audiencia, scopes y autorización.

Para una operación sensible, el backend emite un desafío de uso único asociado a la sesión, la operación y una expiración. El cliente ejecuta checks frescos y envía la solicitud y sus resultados por TLS. El backend valida token de acceso, autorización, parámetros y desafío; consume el desafío de forma atómica y aplica su política de riesgo. Los resultados y su fecha son declaraciones del cliente: el desafío limita la reutilización de solicitudes, pero no prueba que los checks se ejecutaron ni autentica la identidad de la app. Play Integrity queda fuera de v1 y puede evaluarse en una versión posterior.

Hashear, cifrar o firmar el resultado dentro del mismo proceso no garantiza que sea correcto: un hook puede alterar el resultado antes de protegerlo o invocar la misma operación con datos falsos. TLS protege el transporte y el desafío limita reutilización; ninguno demuestra la integridad del cliente. Evitar recopilar secretos, rutas o direcciones de memoria en telemetría.

```plantuml
@startuml
actor Usuario
participant Flutter
participant "SDK nativo" as SDK
participant "API propia" as API
Usuario -> Flutter: Operación sensible
Flutter -> API: Solicitar desafío autenticado
API --> Flutter: Desafío, expiración
Flutter -> SDK: Checks frescos
SDK --> Flutter: Resultados por señal
Flutter -> API: Operación + desafío + señales + token de acceso
API -> API: Validar desafío, replay, autorización y política
API --> Flutter: Permitir / verificar más / denegar / reintentar
@enduml
```

## Cuándo comprobar y cómo responder

Ejecutar una comprobación temprana tras cargar las bibliotecas y antes de habilitar operaciones sensibles; repetir al reanudar y antes de cada operación sensible. Una comprobación periódica en primer plano, inicialmente cada 30 segundos en piloto, puede detectar cambios persistentes entre operaciones; medir latencia, energía y falsos positivos antes de fijar la frecuencia. Suspender o reducir la periodicidad en segundo plano y comprobar al volver. Hot reload es una herramienta de desarrollo, no una frontera de seguridad de producción.

Un timer o hilo nativo reduce la dependencia del ciclo Dart, pero puede ser detenido o alterado. Un hook puede existir antes de la primera medición, aparecer entre medición y uso o interceptar el verificador. Por eso ninguna frecuencia garantiza detección y `MATCH` no es autorización. `MISMATCH` describe una diferencia, no identifica su causa; `ERROR` y `UNAVAILABLE` son incertidumbre. Empezar en observación y pasar a respuestas por riesgo con soporte y recuperación para usuarios legítimos.

## Orden de trabajo y aceptación

1. Definir API y formatos versionados, aplicación consumidora, ABIs, variantes y versión mínima Android.
2. Extraer el prototipo de F06–F08 de sus nombres fijos; admitir targets y manifiestos por app. Integrar wrapper y ejemplo sin bloquear usuarios.
3. Agregar identidad de paquete y señales básicas de root con permisos y observabilidad documentados. Mantener red, VPN y CA como señales separadas.
4. Crear generador de manifiestos y verificación CI por artefacto final; probar debug, release y splits para cada ABI soportada.
5. Integrar API sensible con desafío de un solo uso y autorización en servidor; empezar con telemetría y reglas de riesgo configurables.
6. Evaluar en dispositivos físicos y emuladores: arranque normal, hook antes del primer check, hook durante uso, cambio transitorio, incompatibilidad de referencia, errores de lectura, root, VPN, CA de prueba y red no disponible. Medir falsos positivos y recursos.

El SDK se considera listo para un piloto cuando cada estado tenga significado y ruta de recuperación, CI rechace referencias incorrectas y el backend trate las señales locales como datos no confiables. Las decisiones de bloqueo para producción requieren evidencia sobre dispositivos reales y una política de producto aprobada.
