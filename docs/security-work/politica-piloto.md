# SW-005 — Política inicial del piloto de pagos

**Estado:** aprobada por el usuario como política inicial; no implementada. Los plazos, umbrales, responsables y canal de soporte que se indican como pendientes requieren decisiones posteriores. Ámbito: BeexAPP y BeexPaymentWebApi; MposApp permanece como sistema externo. Complementa el [contrato v1](contrato-v1.md) y el [flujo de pagos](piloto-pagos.md).

## Objetivo y límites

En el piloto, recoger resultados del SDK antes de crear una venta y evaluar si sirven para identificar anomalías sin perjudicar a usuarios legítimos. Las señales vienen de un cliente que podría estar manipulado. El servidor conserva las decisiones de autenticación, autorización, validación de QR, estado, saldo e idempotencia; un `MATCH` no autoriza una venta.

## Modo inicial: observación

El SDK ejecuta checks al iniciar, al reanudar y antes de solicitar la creación de venta. El backend registra la recepción y la evaluación de señales sin denegar exclusivamente por ellas. Los controles existentes de identidad, autorización, negocio, replay y límites siguen aplicándose. La periodicidad de 30 segundos es una hipótesis opcional de medición, no un requisito para cada pago.

| Estado recibido | Interpretación | Acción inicial |
| --- | --- | --- |
| `MATCH` / `CLEAR` | No se observó diferencia o indicador dentro de la cobertura del check. | Registrar agregado si corresponde; continuar con controles normales. |
| `MISMATCH` / `DETECTED` | Diferencia o indicador concreto reportado, no prueba definitiva de Frida. | Registrar código y versión; investigar patrones y errores de configuración. |
| `ERROR` / `UNAVAILABLE` | No hay resultado válido para esa comprobación. | Registrar motivo y disponibilidad; no convertir a éxito ni atribuir ataque. |
| Reporte ausente, inválido o tardío | No se dispone de señales interpretables. | Registrar como indeterminado; no bloquear exclusivamente por ello durante observación. |

## Evolución de respuesta

Tras medir resultados por versión de app, Android y modelo, y revisar falsos positivos, el backend puede activar reglas por operación y versión de política: `ALLOW`, `STEP_UP`, `DENY` o `RETRY`. `STEP_UP` requiere un mecanismo de autenticación adicional que exista realmente en el producto; si no existe, no simularlo. `RETRY` debe tener límite y no provocar creaciones duplicadas. Los cambios de enforcement requieren pruebas, despliegue gradual y rollback.

La IP pública observada por la infraestructura confiable es contexto, no identidad. Ante actividad repetida y correlacionada puede aplicarse rate limiting temporal por sesión y, con cautela, por IP, considerando NAT, redes móviles y VPN compartidas. Una denegación por señal aislada o un bloqueo permanente no se activan por defecto. Definir duración, umbrales y excepciones con datos del piloto. Los proxies confiables deben configurarse explícitamente antes de aceptar cabeceras de IP.

## Eventos, privacidad y soporte

Registrar un identificador de evento, fecha del servidor, versión de app/SDK, identificadores y estados de checks, versión de regla, resultado de política y motivo. Guardar IP observada y datos de modelo/versión Android solo si son necesarios para prevención o soporte, con acceso restringido. No registrar tokens, contraseñas, contenido del QR, claves, direcciones de memoria ni inventarios de certificados. Cualquier correlación con usuario o venta debe seguir la política de privacidad aplicable.

Los plazos concretos de retención, responsables de acceso y canal de reclamo **están pendientes** de decisión del propietario y revisión aplicable; no se propone un plazo como si estuviera aprobado. La app debe poder mostrar un identificador de evento cuando una operación se rechace, para que soporte investigue y corrija falsos positivos sin exponer detalles técnicos al usuario final.

## Pruebas y aceptación

- Verificar en entorno autorizado: app sin alteración, cambio cubierto por F06–F08, versión o referencia incompatible, check no disponible y reporte ausente o fabricado.
- Comprobar que autorización de API, desafío expirado o reutilizado e idempotencia funcionan independientemente de la señal local.
- Evaluar red compartida/VPN legítima, reintentos, restauración y errores sin bloquear por falsos positivos durante observación.
- Medir cobertura y error por modelo y versión Android antes de activar reglas; documentar que el primer check puede omitirse o falsearse.
- Acordar umbrales, retención, responsables, soporte, rollback y política de errores antes de producción.

No hay implementación ni evidencia nueva asociada a esta propuesta.
