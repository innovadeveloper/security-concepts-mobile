# F10: evaluar resultados y falsos positivos

## Objetivo

Determinar qué sabemos, qué no podemos concluir y cómo preparar una biblioteca que pueda estudiarse con usuarios reales sin bloquearlos durante el aprendizaje.

## Tres preguntas diferentes

1. **¿Es compatible la referencia?** El resumen esperado debe corresponder al ELF, ABI y variante instalados. Gradle compara los encabezados contra el ELF del APK en debug y release ARM64. En ejecución existe una comparación experimental de identidad, documentada en [F10.08](../diseno-identidad-referencias.md): el caso normal debug pasó; aún faltan incompatibilidad real, errores y release.
2. **¿Coincide la memoria?** F06 y F07 comparan rangos seleccionados. Una discrepancia requiere investigación; una coincidencia no demuestra que todo el proceso esté libre de hooks.
3. **¿Coinciden las referencias dinámicas?** F08 comprueba tres entradas GOT. Sus resultados se interpretan aparte de los bytes de instrucciones.

La ruta informada por el cargador y un resumen coincidente ayudan a correlacionar el ELF instalado, pero la implementación actual no verifica inode/offset ni garantiza una instantánea atómica. El verificador y sus referencias viven dentro del mismo proceso que observan. Ninguna de estas señales demuestra por sí sola que el usuario actuó indebidamente.

## ¿Qué puede parecer una alteración?

| Origen | Ejemplo | Qué investigar |
| --- | --- | --- |
| Compilación o integración | Referencia para otra variante/ABI o JNI no inicializado. | Artefacto exacto, versión, ABI y si el resultado es `ERROR` o `MISMATCH`. |
| Linker y Android | Resolución y reubicación de referencias. | Qué entradas GOT se miden, destinos esperados y versión del sistema. |
| Equipo de desarrollo | Depurador, profiler o build de pruebas. | Separar sesiones de QA de la ejecución normal de release. |
| Dependencia o fabricante | Un SDK o componente puede afectar el entorno y, en algunos casos, instrumentar el proceso. | Identificar si realmente toca la región; no atribuirlo por su sola presencia. |
| Instrumentación deliberada | Hook que modifica instrucciones cubiertas. | Correlacionar con controles y ensayo conocido; una diferencia aislada no identifica su causa. |

La tabla detallada, con hipótesis y formas de diagnóstico, está en [F10](../fundamentals/F10.md). Un cargador o periférico conectado no implica por sí mismo un cambio en memoria de la app; hace falta evidencia de un mecanismo que afecte la región observada.

## Práctica: interpretar una sesión normal

El registro de cinco minutos pertenece a una única ejecución debug en un emulador Android 13 ARM64:

```sh
python3 tools/lab/f10_summarize.py docs/evidence/F10/sesion-debug-log.txt
```

El resultado cuenta 60 `MATCH`, cero `MISMATCH` y cero `ERROR` en cada control. La mediana de duración conjunta fue 1333 µs, con mínimo 1033 µs y máximo 18251 µs. Son muestras consecutivas del mismo proceso, no 60 usuarios independientes: no estiman una tasa poblacional ni falsos negativos.

## Siguiente etapa hacia una biblioteca para tu app

1. Completar F10.08: comprobar casos de referencia ajena, archivo no accesible y release; mejorar la asociación entre biblioteca cargada y archivo. Mantener identidad y memoria como señales separadas.
2. Ampliar F10.01–F10.03: ensayos normales y alterados, distintas ventanas y un caso fuera de cobertura. Registrar qué se probó y qué no.
3. Preparar referencias por artefacto y ABI; hoy la cobertura validada del laboratorio es ARM64, no ARMv7.
4. Probar primero en equipos disponibles y después, si se integra en otra app, en una distribución gradual en modo observación. Medir resultados por control, duración, errores, versión de app, Android, modelo y ABI, minimizando datos y frecuencia de envío.
5. Investigar concentraciones de señales en configuraciones normales y revisar rendimiento antes de definir una política de respuesta. El bloqueo actual afecta solo a una operación local simulada.

[Matriz y evidencia F10](../fundamentals/F10.md) · [línea base experimental](../linea-base-integridad.md) · [backlog de endurecimiento futuro](../backlog-endurecimiento.md)

## F10 paso a paso: comparar la app vulnerable con la protegida

La matriz de F10 organiza experimentos para no confundir «el control existe» con «el control funcionó en un caso observado». Una fila describe el escenario, qué ocurrió sin protección, qué ocurrió con verificaciones, la evidencia disponible y si la comparación está completa o es parcial.

Ejemplo usando la entrada `5`:

```text
Versión F04 sin verificador
  normal:                 5 -> 20
  sustitución controlada: 5 -> 777, sin alerta de integridad

Versión con verificadores, ensayo de observación
  sin hook:   función MATCH / segmento MATCH / GOT MATCH
  con hook:   función MISMATCH / segmento MISMATCH / GOT MATCH
  restaurado: función MATCH / segmento MATCH / GOT MATCH
```

Estos resultados proceden de ensayos documentados con condiciones y builds concretos; no son una prueba estadística simultánea de todas las técnicas. En release se ensayó un hook de observación y se observó el bloqueo de la operación simulada. No se debe convertir ese resultado en la afirmación «todo uso de Frida será detectado».

## ¿Qué es un falso positivo en nuestro caso?

Primero hay que definir qué afirmación se está evaluando. Si un control muestra `MISMATCH`, puede ser una lectura correcta de una diferencia real de bytes. El **falso positivo de una política** aparece si a partir de esa señal concluimos que existe un hook indebido y la causa era, por ejemplo, una referencia incompatible o una condición legítima.

Por eso conviene conservar información en varias capas:

```text
1. Observación: segmento MISMATCH; función MATCH; GOT MATCH.
2. Contexto: app, versión, ABI, Android, referencia y momento.
3. Diagnóstico: investigar build, carga y otras señales.
4. Decisión: observar, pedir revisión o limitar una operación según política validada.
```

En el laboratorio también existe `ERROR`: una comprobación fallida no nos permite afirmar integridad ni demostrar una modificación. Conviene contar esos casos por separado porque pueden revelar problemas de compatibilidad o integración.

### Ejemplo A: referencia de otra compilación

En una segunda app experimental se usó una referencia de la primera. El resultado fue `MATCH / MISMATCH / MATCH`: la función medida conservaba sus bytes, pero el resumen del segmento difería. Después se generaron referencias propias para esa segunda app y los tres controles coincidieron. La diferencia entre las apps se conoce por el experimento, no por el texto `MISMATCH` por sí mismo. [Evidencia de referencia ajena](../evidence/F10/consumidor-referencia-ajena.png).

### Ejemplo B: diferencias de entorno

Una app puede integrar una biblioteca que modifique legítimamente una referencia dinámica, o encontrar un comportamiento distinto de resolución en otra versión Android. Son hipótesis que deben probarse en la configuración concreta; no debemos afirmar que todos los fabricantes, SDK o periféricos modifican el código de nuestra biblioteca. Si solo falla GOT, la pregunta inicial es qué entrada falló y por qué su destino fue distinto.

### Ejemplo C: el comparador no pudo leer

Si no se encuentra la biblioteca, falla JNI o la lectura no está permitida, el resultado puede ser `ERROR`. No podemos concluir «no hay hook» ni «hay hook» a partir de ese error. En el piloto debe registrarse como comprobación no disponible, junto con información suficiente para reproducirlo y sin recoger memoria o datos de usuario innecesarios.

## Cómo investigar un resultado inesperado

1. **Confirmar la observación:** ¿qué control falló y ocurrió una vez o repetidamente? Anotar también `ERROR` y resultados desconocidos.
2. **Comprobar la versión:** ¿el ELF, la referencia, la ABI y la variante corresponden? Revisar la validación de build y la identidad en ejecución cuando esa función haya sido validada para el escenario.
3. **Reproducir con una instalación conocida:** mismo modelo o configuración equivalente, misma versión Android y mismas dependencias. Comparar una ejecución normal con la observada.
4. **Aislar la señal:** función, segmento y GOT no responden a la misma pregunta. Una sola señal puede ser suficiente para abrir una investigación, pero no siempre para atribuir una causa.
5. **Documentar la explicación y volver a probar:** si se corrige la referencia o la lógica, conservar la evidencia anterior y registrar la nueva compilación, en lugar de modificar la línea base sin explicación.

## De una sesión de laboratorio a dispositivos reales

Los diez modelos disponibles son útiles para una primera matriz. Para cada dispositivo conviene registrar también versión de Android, actualización de firmware, ABI, versión de la app y dependencias: dos teléfonos del mismo modelo pueden no ejecutar exactamente el mismo entorno.

Un piloto sin bloqueo puede ayudar a detectar patrones que no vemos en el emulador. Como mínimo, hay que observar cuántas sesiones llegan a cada estado y cuántas comprobaciones se intentaron; una lista que solo contenga alertas no permite calcular una proporción. Las comprobaciones repetidas del mismo teléfono y sesión están relacionadas, por lo que no equivalen automáticamente a usuarios independientes. También debemos medir errores, rendimiento y estabilidad de la versión.

La telemetría debería ser limitada y adecuada a la app: no enviar volcados de memoria ni contenido de usuarios; agrupar o reducir datos cuando sea posible y revisar las obligaciones de privacidad aplicables antes de desplegarla. Los resultados enviados por un cliente tampoco constituyen por sí solos una prueba irrefutable de lo que sucedió en el dispositivo.

## Qué podemos hacer ahora y qué queda por construir

| Ya observado | Todavía pendiente |
| --- | --- |
| Una modificación controlada de función se reflejó en los controles de función y segmento. | Ensayar más técnicas y cambios fuera de los rangos supervisados. |
| Una entrada GOT alterada se reflejó en el control de referencias. | Caracterizar dispositivos y dependencias que puedan producir resultados legítimos distintos. |
| Una sesión normal debug obtuvo 60 comprobaciones `MATCH`. | Estimar el comportamiento en sesiones, modelos y versiones más diversos. |
| Referencias debug y release ARM64 se validan contra el APK en build. | Terminar F10.08 en ejecución y validar ARMv7 antes de afirmarla soportada. |
| Se comprobó una operación local simulada. | Definir y validar una respuesta que sea adecuada para usuarios reales. |

### Preguntas de comprobación de F10

- Si una sesión muestra un `MISMATCH`, ¿sabemos que el usuario instaló Frida? No; conocemos una diferencia que debemos investigar.
- Si un equipo mostró 60 `MATCH`, ¿la tasa de falsos positivos es cero para todos? No; solo conocemos esa sesión y ese entorno.
- Si la identidad del ELF coincide, ¿está íntegra toda la RAM? No; son comprobaciones distintas y hay regiones que el laboratorio no cubre.
- ¿Qué haríamos antes de bloquear una operación real? Evaluar señales y errores en modo observación, ampliar la matriz y definir una política apoyada en evidencia.
