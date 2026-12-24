# Backlog posterior — endurecimiento e integración

Estas tareas son propuestas futuras, fuera del alcance ya validado. No representan protecciones implementadas.

## Compilación y referencias

- [ ] Diseñar y verificar referencias por versión, ABI y variante release, derivadas del artefacto final; automatizar la detección de discrepancias en CI.
- [ ] Investigar autenticidad de referencias y distribución de claves sin presentar una referencia local como raíz de confianza suficiente.
- [ ] Validar permisos y lecturas de memoria ante errores, descargas y concurrencia; evitar caídas por lecturas inválidas.
- [ ] Probar más versiones de Android y dispositivos físicos; medir consumo con repeticiones y orden alternado.

## Protección local y política

- [ ] Analizar el impacto de manipulaciones del verificador, sus dependencias y resultados; documentar límites de cualquier endurecimiento.
- [ ] Evaluar tratamiento de estados desconocidos, accesibilidad y falsos positivos antes de aplicar respuestas restrictivas.
- [ ] Investigar señales de entorno y root por separado, sin equipararlas por sí solas a compromiso.
- [ ] Evaluar ventanas entre comprobación y operación y los efectos del ciclo de vida; no asumir atomicidad ni timeout estricto.

## Servicio y backend

- [ ] Diseñar un protocolo de atestación y decisiones de servidor con protección contra repetición y políticas de expiración.
- [ ] Definir privacidad, minimización, retención y acceso a eventos de seguridad; evitar datos sensibles en registros.
- [ ] Realizar una evaluación independiente y reproducible de amenazas y comparativas antes de cualquier afirmación de equivalencia comercial.
