# Estrategia inicial de resiliencia para la app Flutter

## Objetivo y límite

F01–F10 ya construyeron una base experimental: se observó instrumentación con Frida, se verificaron bytes de una función, un segmento ejecutable y tres referencias GOT, y se ensayaron comprobaciones durante el ciclo de vida y una operación local simulada. Eso sirve para elegir controles y diseñar pruebas; todavía no hace que una app sea imposible de instrumentar. En un dispositivo controlado por el atacante, los controles que viven en el cliente se pueden parchear, omitir o alimentar con resultados falsos. La meta realista es elevar el costo, acortar ventanas, proteger decisiones del servidor y responder con riesgo proporcional.

OWASP clasifica estas medidas como resiliencia frente a manipulación y análisis dinámico, como defensa en profundidad; no reemplazan los controles de autenticación, autorización, protección de datos ni seguridad del backend. [OWASP MASVS-RESILIENCE](https://mas.owasp.org/MASVS/11-MASVS-RESILIENCE/) advierte también que las técnicas específicas de plataforma pueden excluir variantes legítimas de Android.

## Inventario de señales

La tabla reúne familias de señales posibles, no una lista universal cerrada. Los controles varían por amenaza, versión de Android, fabricante y arquitectura. “Avanzado” describe lo demostrado en este laboratorio, no una garantía de producto.

| Familia | Qué puede observar | Estado en este proyecto | Límite principal / siguiente paso |
| --- | --- | --- | --- |
| Integridad de función | Bytes de una función nativa seleccionada | **Avanzado:** `calculate_value`, F06; debug y release ARM64 en resultados posteriores | Solo rango y referencias construidas; cambios previos a la primera verificación, verificador parcheado o estado transitorio pueden evadirlo. |
| Integridad de segmento ejecutable | Bytes del `PT_LOAD` ejecutable de `libtarget.so` | **Avanzado:** un segmento de 2032 bytes, F07; incluye `calculate_value` y `control_value` | Solo segmentos seleccionados y respaldados por archivo; no cubre datos, otras bibliotecas ni todo el proceso. |
| Integridad de referencias | Tres punteros seleccionados de `.got.plt` y sus destinos | **Avanzado:** F08 detecta una entrada alterada | No es CFI; no cubre todas las GOT, vtables, callbacks ni otros punteros indirectos. |
| Momento y ciclo de vida | Inicio, reanudación, periodo y antes de operación | **Avanzado experimental:** F09/F10; latencia observada dependiente del intervalo | Muestreo no atómico; puede perder cambios breves y no garantiza ejecución puntual. |
| Integridad del paquete / procedencia | Firma, versión y origen de instalación; attestation del binario | **Parcial:** referencias por variante y comprobación en build; Play Integrity no integrado como política de backend | Una etiqueta local no autentica el APK cargado. Verificar token/veredicto en servidor y vincularlo a la petición sensible. |
| Debugger / trazas / mapas de memoria | `TracerPid`, mapas ejecutables anónimos, regiones W+X, módulos y puertos conocidos | Pendiente | Señales heurísticas; Frida puede ocultarlas, renombrarse o no usar el patrón buscado. Evitar depender de una sola cadena o puerto. |
| Root / sistema comprometido | `su`, gestores conocidos, propiedades, montajes y APIs de atestación | Pendiente | Root puede ocultarse y hay falsos positivos en ROMs, dispositivos empresariales o herramientas de accesibilidad. Combinar señales locales con Play Integrity. |
| Emulador / entorno virtual | Propiedades del dispositivo, hardware, sensores, telephony y atestación | Pendiente | Las propiedades se falsifican; emuladores legítimos sirven para QA. Política por entorno y riesgo, no bloqueo ciego. |
| Proxy TLS / CA instalada | Configuración proxy, cadena TLS y CA que confía la app | Pendiente | Detectar que hay un certificado instalado no demuestra que el tráfico esté interceptado. Configurar confianza correctamente, validar hostname y, si aplica, pinning. |
| Señales de otras apps / control remoto | Captura, overlay, accesibilidad o apps con capacidad de controlar UI | Pendiente; Play Integrity ofrece un veredicto opcional de riesgo de acceso | El veredicto requiere evaluación en servidor y puede tener restricciones de distribución/servicio. |
| Integridad de datos y protocolo | Nonces, expiración, idempotencia, límites y autorización de cada operación | Fuera del laboratorio actual; **prioridad de producto** | Es la defensa central cuando el cliente está comprometido: el servidor debe decidir y validar, no confiar en un booleano local. |

No hay un denominador universal fiable de “señales totales”: cada familia contiene muchas técnicas y los atacantes cambian sus herramientas. Conviene medir cobertura con una matriz de amenazas y pruebas concretas. Hoy hay **tres familias de integridad de memoria/reference** implementadas y demostradas (función, segmento, GOT), además de orquestación temporal experimental; las señales de entorno, red y atestación están pendientes. Eso no significa tres de todas las señales posibles, ni una cobertura porcentual del universo.

## Integración propuesta en Flutter y Android

### 1. Separar evidencia, política y operación

Mantener un módulo nativo pequeño para leer regiones y producir resultados tipados (`MATCH`, `MISMATCH`, `ERROR`, `UNAVAILABLE`). Dart puede coordinar ciclo de vida y mostrar estado, pero no debe ser la autoridad final para una operación sensible. El backend debe validar identidad, autorización, versión, estado de riesgo y los datos de la petición. Nunca aceptar del cliente “integridad OK” como prueba suficiente.

Para una acción importante, solicitar una comprobación fresca justo antes de construir/enviar la petición y adjuntar un token de Play Integrity ligado mediante `requestHash` o nonce al contenido/operación. El servidor valida el token, frescura, aplicación, dispositivo y reglas de negocio; evita replay y registra decisión/riesgo. Play Integrity está pensado para que el backend responda a veredictos de app/dispositivo y señales de interacción, no para que un booleano Dart desbloquee todo. [Overview oficial](https://developer.android.com/google/play/integrity/overview), [solicitud estándar](https://developer.android.com/google/play/integrity/standard).

En UI, distinguir `MISMATCH` (evidencia de diferencia), `ERROR` (no se pudo comprobar) y falta de servicio/timeout. Para acciones de alto riesgo se puede denegar o pedir autenticación adicional; para lectura de bajo riesgo, limitar funciones o continuar con telemetría. Diseñar una ruta de soporte para falsos positivos. No cerrar la app como única respuesta: un cierre local es fácil de suprimir y empeora el diagnóstico.

### 2. Cuándo comprobar y dónde ejecutar

- **Al inicio:** cargar referencias y validar antes de habilitar operaciones sensibles. Esto detecta modificaciones posteriores a la carga solo si el código de verificación y su referencia siguen intactos; no resuelve un hook instalado antes de la primera comprobación.
- **Al reanudar:** ejecutar una comprobación al volver de segundo plano, antes de reactivar operaciones protegidas.
- **Periódicamente:** usar un timer nativo o coordinador nativo para reducir dependencia del isolate/UI. Un hilo nativo dedicado evita que el hook dependa solo del loop Dart, pero no se vuelve incorruptible: Frida puede enganchar JNI, pthread, el verificador, reloj o el kernel. Poner jitter moderado y backoff para costo; evitar intervalos agresivos como sustituto de una política de riesgo.
- **Antes de una operación sensible:** repetir la comprobación en la misma ruta y mantener la ventana entre check y uso lo más corta posible. La comprobación y el uso no son atómicos; para acciones remotas, la verificación de servidor y atestación son el ancla.
- **Señales independientes:** comprobar memoria, debugger/mapas, root/emulador y estado TLS en componentes distintos, con resultados separados. Diversidad sube el costo de neutralizar todo, pero no evita que un atacante con control total falsifique todos los resultados.

Un timer dentro de C/C++ puede comprobar segmentos y referencias sin depender del callback de Flutter. Debe detenerse o reducir actividad cuando la app esté en background según el producto, manejar destrucción del proceso y evitar carreras con descarga de bibliotecas. El timer no debe invocar funciones no seguras desde señal/handler; use un hilo normal, sincronización y buffers acotados. Registre latencia y errores sin incluir secretos. F09 midió observaciones de CPU y demora en un solo emulador; antes de fijar intervalos en producción, medir en dispositivos reales y con varias sesiones.

### 3. Mitigar instrumentación y cambios de código

Conservar F06–F08 como capas, actualizar referencias por ABI/variante desde el artefacto final y hacer que CI falle si el header no corresponde al ELF empaquetado. En runtime validar que las bibliotecas esperadas están cargadas; revisar rangos ejecutables anónimos o W+X, módulos/mapas sospechosos y debugger como señales adicionales. Las búsquedas de `frida-agent`, nombres de puertos o rutas son indicadores débiles, nunca condición única.

Proteger rutas de alto valor: validación de transacciones, cálculo de autorización, material criptográfico y límites. No guardar claves maestras en Dart/C++; usar Android Keystore para claves no exportables cuando el caso lo permita y validar operaciones en servidor. Ofuscar Dart/Android y quitar símbolos de release eleva el costo, pero no detiene instrumentación dinámica.

Play Integrity puede aportar `appIntegrity`, `deviceIntegrity`, `accountDetails` y, si se habilita, `appAccessRiskVerdict`; revisar cada campo y política del servicio vigente, validar tokens en backend y prever usuarios sin Google Play/servicios. No reemplaza chequeos locales ni es una API de detección Frida perfecta.

### 4. Root y emulador

Combinar indicadores locales: binarios/paths de `su`, propiedades de build, montajes escribibles, gestores conocidos, capacidades de depuración y anomalías de mapas. Mantener listas actualizables, reducir falsos positivos y recopilar solo el resultado necesario. Un atacante con root puede interceptar filesystem/property/API y falsificar cada indicador. La atestación del dispositivo aporta una fuente distinta, aunque depende de Google Play y de la configuración de distribución.

Para emulador, usar propiedades, hardware/driver, sensores y Play Integrity; cada propiedad aislada se puede falsificar. Decidir según contexto: bloquear operaciones financieras de alto impacto o permitir modo limitado, mientras QA usa builds de prueba. No bloquear automáticamente todos los dispositivos que parezcan virtualizados si existe un caso legítimo.

### 5. Proxy, CA y TLS

No basar la protección en detectar una app de proxy ni en enumerar certificados del sistema. Configurar Android Network Security Configuration para confiar en CAs de sistema y **no agregar el almacén de usuario** en release (Android moderno ya tiene defaults que excluyen CAs de usuario para apps que apuntan a API 24+; declarar la política explícitamente facilita revisión). Mantener cualquier CA de laboratorio exclusivamente en `debug-overrides`/debug manifest y comprobar que el recurso no llegue a release. [Network Security Configuration oficial](https://developer.android.com/privacy-and-security/security-config).

Validar TLS y hostname con el stack usado por cada cliente. Si el modelo de amenaza lo justifica, aplicar pinning de clave pública/certificado con pins de respaldo y plan de rotación. El pinning dificulta MITM con CA añadida, pero un atacante puede hookear la validación en proceso; por eso combinarlo con atestación y límites de backend. No implementar un `TrustManager` que acepte todo. Flutter puede usar distintos stacks (Dart `HttpClient`, plugins Android/WebView); verificar cada canal de red por separado. Una CA presente en Ajustes no implica vulnerabilidad si la app no confía en ella.

## Secuencia de trabajo

1. Cerrar F09/F10 como línea base, documentar qué se ha probado en debug y release y hacer CI validar referencias por build/ABI.
2. Definir activos y operaciones sensibles de la app real, backend disponible, distribución (Play u otra) y tolerancia a falsos positivos.
3. Auditar TLS de todos los clientes Flutter/Android; excluir CAs de usuario en release, controlar cleartext y probar proxy propio en laboratorio; decidir pinning solo con estrategia de rotación.
4. Integrar Play Integrity con validación en backend y reglas graduales; empezar en modo observación.
5. Añadir señales locales de debugger/instrumentación, root y emulador; medir en dispositivos físicos, ROMs de fabricante, perfiles empresariales y emuladores permitidos.
6. Conectar F06–F08 a inicio, reanudación y operaciones sensibles. Mantener periodicidad configurable, medir recursos y no convertir `ERROR` en `MATCH`.
7. Ejecutar pruebas autorizadas: app normal, hook antes de primera comprobación, hook durante uso, cambios transitorios, biblioteca ausente, proxy/CA de usuario, CA del sistema, root visible/oculto, emulador y fallos de attestation/red. Comprobar falsos positivos y restauración.
8. Pasar de observación a respuesta por riesgo: autenticación reforzada, denegar una operación puntual, enfriar límites o bloquear sesión. Mantener telemetría minimizada, privacidad, soporte y revisión de cambios de política.

## Límites que deben quedar visibles

No existe una forma solo-client de garantizar que Frida “no pueda” instrumentar la app en un Android bajo control del atacante. Una comprobación periódica reduce la ventana para ciertos cambios persistentes, pero puede ser desactivada, falsificada o corrida después del hook. El cliente puede retrasar al atacante y aportar señales; el servidor conserva la decisión de seguridad. La cobertura actual es una selección útil y demostrada, no una certificación ni un porcentaje del catálogo de técnicas.

La estrategia prioriza proteger operaciones y datos, no prometer invisibilidad o invulnerabilidad. Cambios en Android, Flutter, NDK, TLS, Play Integrity y políticas de distribución requieren revalidar pruebas y documentación antes de release.

## Catálogo detallado de checks anti-Frida

Fuente inicial: tabla proporcionada para esta estrategia. Los indicadores son heurísticos y no identifican por sí solos a Frida. El entorno Android limita la visibilidad de procesos, archivos y sockets; un resultado vacío puede significar falta de acceso. **Pendiente** indica que el laboratorio aún no implementa ni valida el check.

| Categoría | Check | Qué observa | Estado y limitación |
| --- | --- | --- | --- |
| Artefactos | Cadenas de módulos en `/proc/self/maps` | Mapeos con nombres de agentes conocidos | Pendiente; nombres y rutas pueden cambiar, y un módulo puede carecer de nombre reconocible. |
| Artefactos | Nombres de hilos | Nombres asociados a runtimes conocidos | Pendiente; nombres no son identidad y pueden cambiar; existen coincidencias legítimas. |
| Artefactos | Archivos conocidos | Archivos de herramientas en rutas observables | Pendiente; sandbox y permisos limitan acceso; ausencia no demuestra nada. |
| Artefactos | Procesos | Nombres de procesos conocidos | Pendiente; Android restringe visibilidad y los nombres pueden cambiar. |
| Artefactos | Sockets Unix | Nombres de sockets de herramientas conocidas | Pendiente; visibilidad y nombres variables. |
| Memoria | Marcadores de motor o firmas en memoria | Cadenas o patrones conocidos de componentes | Pendiente; firmas cambian por versión y pueden coincidir con datos legítimos. |
| Depuración | `TracerPid` | Traza mediante `ptrace` cuando el sistema la informa | Pendiente; no cubre toda instrumentación y puede ser alterado. |
| Memoria | Mapeos anónimos ejecutables | Regiones ejecutables sin archivo identificable | Pendiente; JIT y runtimes legítimos también las usan. |
| Red local | Puertos conocidos | Servicios locales escuchando en puertos seleccionados | Pendiente; puerto distinto o inaccesible no implica ausencia, y puede haber conflictos legítimos. |
| Integridad | Hash o CRC de código | Diferencias en los bytes cubiertos | **Implementado experimentalmente:** SHA-256 de función F06 y segmento F07; no atribuye el cambio a Frida. |
| Memoria | Permisos de páginas ejecutables | Páginas simultáneamente escribibles y ejecutables | Pendiente; permisos cambian con el tiempo y un hook no requiere necesariamente una página RWX persistente. |
| Comportamiento | Tiempos de ejecución | Retrasos anómalos durante una operación | Pendiente; carga, temperatura y planificación producen gran variación. |
| Descriptores | Tuberías y descriptores | Patrones de comunicación observables en descriptores | Pendiente; presencia legítima y visibilidad limitada impiden concluir por sí solas. |
| Módulos | Exportaciones conocidas | Símbolos públicos asociados a herramientas | Pendiente; símbolos pueden no exportarse o cambiar. |
| Referencias | GOT y destinos esperados | Redirección de entradas seleccionadas | **Implementado experimentalmente:** tres entradas en F08; otras referencias quedan fuera. |
| Aplicación | Firma y certificado de paquete | Reempaquetado o firma distinta a la esperada | Pendiente como política de producto; validación local puede alterarse; complementar con atestación en servidor. |
| Aplicación | Código Dart AOT / artefacto | Diferencias en el artefacto seleccionado | Pendiente; requiere definir qué archivo o región, variante y referencia se validan. Comprobación nativa también es alterable. |

Cada lectura puede ser alterada por un atacante con control del proceso o del sistema. Registrar `DETECTED`, `CLEAR`, `ERROR` o `UNAVAILABLE`, junto con versión de la regla; no convertir una lectura fallida en ausencia. Una señal débil aislada debe entrar en observación antes de provocar bloqueos.

## Contrato inicial para tres comprobaciones y backend

**Alcance v1:** función, segmentos y referencias de la biblioteca de la aplicación protegida. Cada resultado incluye `status` (`MATCH`, `MISMATCH`, `ERROR`, `UNAVAILABLE`), `reason_code`, identificador de referencia y duración. El conjunto incluye versión de esquema, versión de app, variante, ABI y tiempo de generación. Son datos declarados por el cliente y no constituyen una atestación. La app no envía hashes de memoria, direcciones, certificados ni datos personales por defecto.

**Respuesta de política:** el cliente permite que la UI muestre los resultados; el servidor decide si autoriza la operación. En una primera etapa, recopilar tasas y falsos positivos; después aplicar reglas por riesgo: `MISMATCH` en una operación sensible puede denegarse; `ERROR`/`UNAVAILABLE` se trata como incertidumbre, con reintento, autenticación adicional o denegación según operación. No prometer que `MATCH` signifique ausencia de Frida.

**Vinculación de petición:** para cada operación sensible, el backend emite un desafío de uso único con caducidad y contexto de sesión; el cliente obtiene resultados frescos y un token Play Integrity ligado a un hash canónico del desafío y de los datos relevantes de la operación. El backend verifica el token con Google, paquete, certificado y versión esperados, veredictos de dispositivo, vínculo, plazo, sesión y uso único, y aplica autorización e idempotencia. Un atacante en control del cliente puede falsear las tres señales locales; Play Integrity tampoco atestigua directamente esos valores ni garantiza que el proceso esté libre de hooks. Su ausencia o fallo debe tener una política explícita para distribución sin Google Play y cortes de servicio.

```plantuml
@startuml
actor Usuario
participant "Flutter" as App
participant "libintegrity.so" as Native
participant "Play Integrity" as Play
participant "Backend" as API
Usuario -> App: Solicita operación sensible
App -> API: Solicitar desafío autenticado
API --> App: challenge, expiración, contexto
App -> Native: verify_all(manifest_id)
Native --> App: función, segmento, GOT + estados
App -> Play: Solicitar token con requestHash
Play --> App: token
App -> API: operación + challenge + token + señales
API -> Play: Validar token
Play --> API: veredictos verificados
API -> API: Validar vínculo, expiración, replay,\nidentidad, autorización y política de riesgo
API --> App: permitir / rechazar / pedir verificación adicional
App --> Usuario: Resultado
@enduml
```

El servidor debe calcular el mismo hash a partir de una serialización canónica y no confiar en el hash enviado por el cliente. No registrar tokens completos ni secretos. Si los datos de la operación cambian, obtener una nueva prueba vinculada. El momento de validez del token y su protección frente a repeticiones dependen del tipo de petición de Play Integrity; seguir la documentación vigente para Standard o Classic.

## Biblioteca distribuible para varias apps

Propuesta de producto, aún no implementada: empaquetar el motor C/C++ común como módulo Android AAR con un `.so` por ABI y una interfaz estable C/FFI, además de un wrapper Flutter. Cada app aporta configuración y un manifiesto generado de sus propios ELF finales; nunca reutilizar offsets o hashes de otra app o build. El manifiesto identifica esquema, paquete, versión/build, variante, ABI, biblioteca objetivo, build ID cuando exista, regiones y referencias GOT esperadas. Validar tamaños, offsets, límites y versión antes de consumirlo; cualquier incompatibilidad devuelve `ERROR` o `UNAVAILABLE`.

Contrato C conceptual: `integrity_init(config, manifest)`, `integrity_check_all(reason, result)` e `integrity_shutdown()`. El resultado es una estructura versionada con tamaño explícito y estados separados; el llamador posee buffers según reglas documentadas. Definir concurrencia, cancelación, errores y vida útil antes de publicar. Las opciones por app incluyen bibliotecas protegidas, checks habilitados, política de versión y tiempos; la política de bloqueo permanece en el backend.

Pipeline por app: compilar ELF objetivo → extraer del artefacto final de la variante y ABI → generar manifiesto → incorporarlo al componente verificador → reconstruir y comparar con el ELF empaquetado final en CI → firmar y distribuir. Si la incorporación altera el ELF objetivo o el empaquetado, repetir hasta confirmar coincidencia y fallar CI si no coincide. Para AAB verificar los APK/splits efectivamente distribuidos. Mantener claves de firma y generación en CI, y registrar procedencia y versión del manifiesto. Un manifiesto embebido no es raíz de confianza; autenticidad de app y política requieren controles externos. F10 documenta la automatización debug y referencias separadas por variante para este laboratorio; generalizarla a N apps es trabajo pendiente.

## Frecuencia inicial y criterios de aceptación

Configuración propuesta para piloto, no garantía temporal: una comprobación tras cargar bibliotecas y antes de habilitar operaciones sensibles; otra en cada reanudación; otra fresca antes de cada operación sensible; y en primer plano una periódica inicial cada 30 segundos, configurable por producto. En segundo plano suspender el timer y comprobar al volver. Evitar solapamientos y conservar fecha/edad del último resultado; un timeout produce `ERROR`, no éxito. Si la operación requiere estado fresco, no reutilizar el resultado periódico como sustituto de una comprobación nueva. Ajustar frecuencia tras medir batería, latencia y falsos positivos en dispositivos reales.

Para aceptar la integración: CI demuestra manifiesto correcto por app/variante/ABI y falla ante cambio de ELF; UI y backend diferencian los cuatro estados; ensayos autorizados cubren hook antes de primera comprobación, durante uso, transitorio, GOT alterada, error de lectura, reanudación y ausencia de red/Play; el backend rechaza token inválido, desafío vencido o reutilizado y operación modificada. Medir resultados sin prometer detección instantánea ni invulnerabilidad.

## Casos de uso: WSO2 IS y ciclo de vida

### Autenticación contra WSO2 Identity Server

El objetivo práctico es reducir el riesgo de que una sesión o un flujo de autenticación se manipule con hooks, proteger tokens y evitar que el cliente declare por sí mismo que está íntegro. La app debe usar Authorization Code con PKCE mediante navegador del sistema/AppAuth, validar `state`, `nonce`, issuer, audience, expiración y firma de tokens según el estándar OIDC, y no incrustar secreto de cliente en la app móvil. Para acceso a recursos propios, la API debe validar access token, scopes/audience y autorización en cada petición. La app nunca debe enviar el password del usuario a un endpoint nativo propio ni registrar tokens en logs.

Contrato de flujo sugerido:

1. Flutter pide `preflight(AUTH_START)` al módulo de integridad antes de abrir el navegador. Evalúa función/segmento/GOT y señales locales disponibles; regresa estado por check y política sugerida.
2. Si la política local permite seguir, Flutter inicia OIDC Authorization Code + PKCE. Estos checks no prueban que no exista hook y no deben modificar la validación OIDC.
3. Al volver del redirect, Flutter valida el resultado OIDC mediante el cliente establecido y ejecuta `preflight(AUTH_COMPLETE)` antes de intercambiar código o guardar tokens. El backend sigue validando el token y el estado de sesión.
4. Para riesgos altos, la app solicita al backend un desafío de integridad; el backend exige un token de Play Integrity ligado a ese desafío y decide si permite crear/renovar sesión. WSO2 autentica identidad; la API de negocio aplica la política de riesgo. No trasladar a WSO2 una señal local sin verificación servidor-servidor.
5. Si hay `MISMATCH`, bloquear el intercambio/operación de alto riesgo o pedir un canal de recuperación. Si hay `ERROR`/sin attestation, diferenciar indisponibilidad de evidencia de manipulación y aplicar una política explícita.

No hay una integración genérica donde WSO2 IS valide directamente los bytes de memoria de la app. La comprobación local puede ser saltada; Play Integrity puede reforzar el flujo si el backend valida su token. Si se integra un authenticator o extensión personalizada de WSO2, debe recibir una evidencia verificable por servidor y un desafío anti-replay, no un campo `integrity=true` enviado por Flutter. Confirmar las capacidades concretas de versión/configuración de WSO2 antes de diseñar ese adaptador.

### Arranque, reanudación y recarga

“Recarga” debe distinguir tres eventos: inicio de proceso (cold start), reanudación desde background y Flutter hot reload. Hot reload es una herramienta de desarrollo; no es una frontera de seguridad de producción. Para producción:

- En `Application`/`MainActivity`, cargar el módulo nativo y ejecutar una comprobación temprana de disponibilidad/configuración. Evitar hacer trabajo de hash pesado en el hilo principal.
- En el primer isolate de Flutter, correr `preflight(APP_START)` antes de habilitar navegación u operaciones sensibles. Registrar resultado con generación de proceso y hora monotónica.
- En `AppLifecycleState.resumed`, correr `preflight(RESUME)` antes de habilitar de nuevo operaciones sensibles.
- Antes de inicio/completado de autenticación y cada operación sensible, solicitar una comprobación fresca. Un resultado viejo no se reutiliza como si fuera actual.
- En foreground, un hilo nativo puede ejecutar controles periódicos complementarios. No existe garantía de que el hilo gane contra Frida: un hook puede estar activo antes del arranque, atacar JNI o falsear el resultado. Diseñar el arranque como una capa más y apoyar decisiones de servidor con atestación.

La estrategia no debe decir “detectó Frida” si solo observó `MISMATCH`: usar `TAMPER_SUSPECTED` o `INTEGRITY_MISMATCH`, porque el cambio puede venir de otra instrumentación, parche, variante incorrecta o bug de build. `FRIDA_INDICATOR` se reserva para checks específicos (por ejemplo, marcador o endpoint conocido), igualmente con score/confianza y limitaciones.

## Contratos nativos propuestos

No recomiendo una `.so` por cada verificación. Para una primera biblioteca distribuible, usar dos módulos lógicos y una fachada estable:

| Componente | Responsabilidad | Ejemplos de API conceptual |
| --- | --- | --- |
| `libtarget.so` o biblioteca de la app | Código/funciones de negocio que se quieren proteger; no debe conocer política anti-Frida | símbolos de negocio; no exponer memoria interna innecesariamente |
| `libintegrity.so` | Descubrimiento ELF y verificaciones de función, segmento, GOT y checks futuros | `integrity_init`, `integrity_check(request, result)`, `integrity_get_capabilities`, `integrity_shutdown` |
| wrapper Flutter/Dart | FFI, serialización de estado, ciclo de vida y llamadas al backend | `IntegrityService.preflight(reason)` y resultados tipados |

Dos `.so` bastan para el primer producto porque separan el objetivo de la biblioteca verificadora. Dentro de `libintegrity.so`, separar archivos C/C++ por subsistema (manifest, ELF discovery, code checks, reference checks, environment checks) y mantener una sola ABI pública. Más `.so` solo convienen si se distribuye un SDK con dependencias/actualización independientes o si se necesita aislar un componente; aumentan carga, resolución de símbolos, superficie de empaquetado y referencias por artefacto. El verificador también puede ser hookeado; no gana confianza por vivir en una biblioteca aparte.

Contrato C ABI sugerido, versión 1:

```c
typedef enum { INTEGRITY_MATCH, INTEGRITY_MISMATCH,
               INTEGRITY_ERROR, INTEGRITY_UNAVAILABLE } integrity_status;
typedef enum { CHECK_FUNCTION, CHECK_EXEC_SEGMENT, CHECK_REFERENCE,
               CHECK_DEBUGGER, CHECK_MEMORY_MAP } integrity_check_id;
typedef enum { REASON_APP_START, REASON_RESUME, REASON_AUTH_START,
               REASON_AUTH_COMPLETE, REASON_SENSITIVE_OPERATION,
               REASON_PERIODIC } integrity_reason;

typedef struct {
  uint32_t struct_size;
  uint32_t schema_version;
  integrity_check_id check_id;
  integrity_status status;
  uint32_t reason_code;
  uint64_t duration_us;
  uint64_t observed_at_monotonic_ms;
} integrity_check_result;

int32_t integrity_init(const integrity_config_v1 *config);
int32_t integrity_check(const integrity_request_v1 *request,
                        integrity_result_v1 *out_result);
int32_t integrity_get_capabilities(integrity_capabilities_v1 *out_caps);
void integrity_shutdown(void);
```

Los structs llevan `struct_size` y versión para poder evolucionar sin romper consumidores. El contrato debe definir quién asigna/libera memoria, alineación, thread safety, reentrancia, timeout, códigos de error y compatibilidad ABI. El módulo nativo devuelve observaciones; **no** decide si autenticar, bloquear cuenta o cerrar app. La fachada Dart transforma el resultado, y la política de sesión/riesgo vive en backend.

`integrity_init` carga manifiesto por variante/ABI y valida configuración. `integrity_check` acepta motivo, lista de checks y límite de tiempo; retorna un resultado por señal, no un booleano agregado. FFI síncrona solo para llamadas pequeñas; para scans potencialmente lentos, invocar desde isolate/worker y definir que timeout no cancela necesariamente una llamada C++ bloqueada. No pasar punteros Dart temporales a trabajo asíncrono.

Configuración distribuible: `application_id`, variante (`debug`, `release`, flavors), ABI, `manifest_schema`, `manifest_id`, build/version esperados, reglas habilitadas, periodicidad y modo de política. Secrets no van en esta configuración. Los manifiestos se generan desde el artefacto final por app/variant/ABI; el paquete del SDK incluye manifests de cada variant permitida o un asset firmado/verificado según el modelo. La CI del consumidor comprueba que la región objetivo no cambió después de generar referencias. Para debug permitir referencias de laboratorio; release debe fallar el build ante referencia ausente o incompatible. No usar una referencia universal entre clientes.

## Contrato de aplicación y respuesta para autenticación

La interfaz Dart debería recibir un objeto semejante a:

```json
{
  "schemaVersion": 1,
  "appBuild": "com.example.app:2.4.0+240:release:arm64-v8a",
  "reason": "AUTH_COMPLETE",
  "observedAtMonotonicMs": 9182331,
  "checks": [
    {"id":"FUNCTION","status":"MATCH","durationUs":420},
    {"id":"EXEC_SEGMENT","status":"MATCH","durationUs":810},
    {"id":"REFERENCE","status":"MATCH","durationUs":690}
  ]
}
```

Este objeto es evidencia diagnóstica no confiable, no credencial. En backend enviar `checks` junto con request id, sesión, desafío y token de attestation; limitar tamaño/rate y evitar datos que permitan fingerprinting innecesario. Backend devuelve decisión (`ALLOW`, `STEP_UP`, `DENY`, `RETRY`) y código de razón estable; nunca devuelve detalles que ayuden a ajustar evasiones. Correlacionar telemetría de forma minimizada.

Para `AUTH_START`, usar resultado local solo para advertencia/telemetría o frenar temporalmente un flujo de alto riesgo. Para `AUTH_COMPLETE`, volver a medir y requerir token server-verificable si la política lo exige. Durante sesión, volver a medir al reanudar y antes de renovar token/operación crítica. Los hooks pueden instalarse antes de `AUTH_START`, entre checks o en la capa HTTP/OIDC; por eso proteger también TLS, validar tokens en WSO2/API y reducir el valor de una sesión robada con expiración y revocación apropiadas.
