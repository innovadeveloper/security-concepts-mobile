# Catálogo inicial de reglas de seguridad v1

**Estado:** propuesta versionada para que el backend implemente SW-206. No existe todavía una API del backend en este repositorio que la almacene o aplique. Los niveles describen la fuerza de la observación para la afirmación escrita; no son probabilidades de fraude ni puntuaciones que deba enviar el cliente.

## Reglas

| `checkId` | Afirmación que respalda un hallazgo | Confianza cualitativa | Falsos positivos y límites conocidos | Tratamiento inicial sugerido |
|---|---|---|---|---|
| `PACKAGE_IDENTITY` | El paquete o firmante observado no coincide con la referencia configurada. | Media para detectar una discrepancia; baja para atribuir intención. | Variantes, claves de debug, rotación de firma y referencia de despliegue desactualizada. El SDK solo compara; no hace confiable el resultado. | Revisar variante y referencia; correlacionar con autenticación y versión. No bloquear por sí sola en el piloto. |
| `ROOT_SU_PATH` | Se observó un artefacto `su` en una ruta consultada. | Media cuando se observa; baja cuando no aparece. | Ocultamiento, permisos, rutas nuevas y software legítimo. `PERMISSION_DENIED` es observabilidad parcial, no `CLEAR`. | Conservar estado y observabilidad; correlacionar con otras señales. |
| `ANDROID_DEBUG_BUILD` | Android informa un tipo de build de depuración o desarrollo según la regla configurada. | Media para describir el build; baja como señal de ataque. | Emuladores y builds legítimos de QA; `userdebug` no prueba root ni Frida. | Contexto de QA; no denegar por sí sola. |
| `TRACER_PID` | `/proc/self/status` informa un `TracerPid` distinto de cero durante la lectura. | Media para indicar trazado en ese instante. | Depuradores autorizados; puede no observar agentes que no usan `ptrace`; valor manipulable en proceso comprometido. | Señal temporal; correlacionar con integridad y política de variante. |
| `FRIDA_MODULE_MARKERS` | Los mapas del proceso contienen nombres que coinciden con los marcadores configurados. | Media-alta para la coincidencia textual; baja para afirmar que toda instrumentación fue detectada. | Nombres reutilizados, renombrado, carga anónima, cambios entre lecturas o manipulación del proceso. `CLEAR` solo significa que esos marcadores no aparecieron. | Tratar coincidencia como evidencia relevante y revisar junto con integridad; no interpretar ausencia como limpieza. |
| `EMULATOR_BUILD_MARKERS` | Propiedades seleccionadas de Android coinciden con marcadores de emulador. | Media para clasificar esos marcadores; baja para fraude. | Entornos virtuales legítimos, dispositivos con propiedades modificadas y falsificación de valores. | Aplicar política de canal/operación; no bloquear pagos por sí sola. |
| `ACTIVE_NETWORK_VPN` | La red predeterminada visible para la app tiene transporte VPN. | Alta para afirmar ese transporte en el instante observado; baja para identificar proveedor o riesgo. | VPN corporativa o personal legítima, split tunneling y cambios de red. No identifica WireGuard por sí sola. | Contexto de red. Nunca equivale por sí sola a MITM o ataque. |
| `ACTIVE_NETWORK_PROXY` | La red predeterminada visible para la app expone un proxy HTTP configurado. | Alta para la configuración observada; baja para afirmar interceptación efectiva. | Proxy institucional o de laboratorio; proxy transparente no visible. | Contexto de red; probar el stack HTTP por separado. |
| `DEFAULT_HTTP_PROXY` | Android expone un proxy HTTP predeterminado a esta app. | Alta para la configuración expuesta; baja para afirmar que cada cliente lo use o que exista MITM. | Configuración global, proxy legítimo y diferencias entre clientes. Correlaciona con `ACTIVE_NETWORK_PROXY`; no sumar como evidencia independiente. | Contexto de red; validar TLS/pinning en cada cliente de transporte. |

## Reglas del evaluador del backend

1. El servidor selecciona la regla por la pareja `checkId` + `ruleVersion`; una regla desconocida o versión futura queda como `UNKNOWN_RULE`, no como `CLEAR`.
2. El servidor recibe el estado como dato no confiable. No acepta del cliente un nivel de confianza, una puntuación de riesgo ni una decisión de autorización.
3. `ERROR`, `UNAVAILABLE`, `PARTIAL` y ausencia de un check no se convierten en `CLEAR`. El servidor los conserva y aplica la política de disponibilidad definida para la operación.
4. `DETECTED` describe el indicador observado, no una atribución de atacante. VPN, proxy, root y emulador son contexto y requieren correlación con sesión, operación, versión y señales independientes.
5. No sumar como independientes señales que miden el mismo hecho: en particular `ACTIVE_NETWORK_PROXY` y `DEFAULT_HTTP_PROXY`. La frescura monotónica declarada por el cliente tampoco prueba frescura ante el servidor.
6. En el piloto, el catálogo sirve para observación y métricas. Una transición a `STEP_UP` o `DENY` requiere política separada, umbral medido y ruta de recuperación.

## Ejemplo de entrada de catálogo

```json
{
  "catalogVersion": 1,
  "checkId": "ACTIVE_NETWORK_VPN",
  "ruleVersion": 1,
  "claim": "La red predeterminada visible para la app tiene transporte VPN",
  "confidence": "HIGH_FOR_TRANSPORT_OBSERVATION",
  "falsePositives": ["VPN corporativa", "VPN personal", "VPN de laboratorio"],
  "limitations": ["No identifica proveedor", "No demuestra MITM", "Split tunneling puede excluir la app"],
  "initialAction": "OBSERVE"
}
```

El ejemplo define datos de regla; no es un contrato HTTP ni implica que el SDK firme el reporte. El backend debe mantener su catálogo en configuración controlada y versionada.

## Pendiente para cerrar SW-206

- Implementar persistencia/carga versionada en el backend Java/Spring Boot.
- Definir el esquema final del reporte y su validación junto con el desafío de sesión.
- Medir falsos positivos por dispositivo y variante antes de asignar reglas de decisión.
- Añadir migraciones, pruebas del evaluador y revisión de retención/acceso cuando exista el módulo backend en el workspace.
