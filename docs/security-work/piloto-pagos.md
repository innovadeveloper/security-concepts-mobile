# Piloto: protección del flujo de venta QR

## Alcance

Primera app: BeexAPP Flutter. Backend: BeexPaymentWebApi en Java/Spring Boot, mantenido por el propietario. El flujo existente crea una venta por HTTPS y publica eventos MQTT; MposApp, embebida en un equipo propietario, participa como sistema externo. Este piloto modifica BeexAPP y su backend; no requiere integrar el SDK ni cambiar MposApp. La configuración concreta de MQTT/TLS y del broker aún debe confirmarse. El SDK Android está propuesto; no modifica el flujo de WSO2 y Play Integrity queda fuera de v1.

## Puntos propuestos de control

| Momento | Control propuesto | Responsable |
| --- | --- | --- |
| Arranque / reanudación | Recoger señales locales e integridad de forma asíncrona. | SDK en BeexAPP; resultados no atestados. |
| Antes de crear venta | Ejecutar checks frescos y adjuntar reporte con identificador de petición y desafío de un solo uso asociado a usuario y operación. | BeexAPP y API. El backend valida sesión, autorización, desafío y parámetros; el reporte puede falsificarse. |
| Creación y reintento | Vincular usuario, QR, importe/contexto y clave de idempotencia; establecer estados permitidos. | API y persistencia; confirmar el modelo exacto de operación. |
| Mensaje MQTT | TLS con validación de certificado y hostname; credenciales individuales, autorización por tópico y mínimo privilegio. | Configuración del broker y clientes, pendiente de inventario. |
| Evento recibido | Tratar el evento de BeexAPP como notificación; confirmar estado y detalles por API autenticada antes de mostrar el resultado definitivo. | BeexAPP y API; incorporar identificador, versión/secuencia y control de duplicados según semántica acordada. |
| Confirmación externa | El backend debe aplicar autenticación y autorización disponibles, validar estado, saldo y reglas, y gestionar duplicados. | API; conservar compatibilidad con el protocolo existente de MposApp. Una señal de BeexAPP no acredita a MposApp. |

La comprobación local no puede demostrar al servidor que no se ha omitido un hook. Un desafío limita replay; no garantiza ejecución del SDK. El backend no debe aceptar un `MATCH` como autorización de pago. El hash del reporte, una firma local o el cifrado no subsanan esa limitación. Comenzar recopilando resultados minimizados y calibrando falsos positivos antes de aplicar bloqueos.

## Flujo conceptual

```plantuml
@startuml
actor Usuario
participant BeexAPP as App
participant "SDK local" as SDK
participant BeexPaymentWebApi as API
participant "BD / estado" as DB
participant MQTT
participant MposApp as POS
Usuario -> App: Escanear QR
App -> API: Solicitar desafío autenticado
API --> App: Desafío de un solo uso
App -> SDK: Verificación fresca
SDK --> App: Señales e integridad
App -> API: Crear venta + desafío + reporte + idempotencia
API -> API: Autorizar y evaluar riesgo (reporte no confiable)
API -> DB: Validar reglas y crear venta
API -> MQTT: Publicar evento de venta
MQTT -> App: Notificar cambio de estado
MQTT -> POS: Notificar cambio de estado
App -> API: Consultar estado autenticado
POS -> API: Confirmar venta autenticada
API -> DB: Validar saldo, transición e idempotencia; registrar
API -> MQTT: Publicar resultado
MQTT -> App: Notificar resultado
App -> API: Confirmar estado final autenticado
@enduml
```

Es una propuesta de controles; no describe garantías ya implementadas ni sustituye el diagrama operativo original. El diseño transaccional debe contemplar fallos y recuperación entre Redis, las dos bases y MQTT, así como duplicación/reordenación de eventos. No asumir atomicidad entre sistemas diferentes.

## Preguntas para implementación

1. ¿Qué librerías y transportes usa BeexAPP para HTTPS y MQTT? ¿Se usa MQTT sobre TLS, puerto y autenticación de cliente?
2. ¿Cómo autentica la API actualmente las solicitudes externas de confirmación y cómo se delimitan los tópicos por venta/cliente? El objetivo es integrar el backend sin exigir cambios en el equipo propietario.
3. ¿Qué datos exactos definen una venta y cuál es la operación irreversible? ¿Existe clave de idempotencia y política de reintentos?
4. ¿Cómo se coordinan hoy el registro en ambas bases, Redis y la publicación MQTT ante fallos parciales?
5. ¿Qué sabores y versiones Android deben entrar en el primer piloto y qué stack TLS usará cada cliente?
