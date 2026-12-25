# Guía de aprendizaje: integridad de memoria en Android

Esta guía acompaña al laboratorio Flutter y C++ propio. Su objetivo es entender cómo identificar cambios en regiones nativas cargadas en memoria, interpretar las señales y preparar una futura biblioteca de seguridad. Está escrita para leerse después de tu documento F03; puedes volver a la primera parte cuando necesites repasar.

## Recorrido

1. [F03 y F04: de ELF a un hook controlado](01-memoria-y-frida.md): procesos, carga, observación e instrumentación de la app propia.
2. [F05 a F07: referencias, función y segmento](02-verificacion-memoria.md): cómo se compara memoria con una referencia y qué regiones cubre cada verificador.
3. [F08 y F09: referencias de ejecución y ciclo de vida](03-referencias-y-ciclo.md): GOT, comprobaciones durante el uso y respuesta del panel.
4. [F10: evidencia, falsos positivos y siguientes pasos](04-evaluacion-y-falsos-positivos.md): leer los resultados, límites y preparación de un piloto de observación.

Los [informes de cada fundamento](../fundamentals/) conservan detalles técnicos, fechas y comandos históricos. La [línea base experimental](../linea-base-integridad.md) resume lo que se ha demostrado. Cuando un documento histórico diga que release no tenía referencia, recuerda que esa era la situación de esa fase: F10 añadió referencias release ARM64.

## Qué hay construido

```text
Flutter: pantalla y servicio de integridad
             | Dart FFI
             v
libtarget.so: función propia de demostración
libintegrity.so: función + segmento + tres referencias GOT
             ^
referencias generadas para el ELF de cada variante
```

El panel de laboratorio simula una operación y puede bloquearla cuando una comprobación falla. La política propuesta para una futura app de usuarios empieza en observación: registrar resultados sin bloquear mientras se estudian compatibilidad y falsos positivos. El laboratorio está limitado a `arm64-v8a`, al emulador y al software propio indicado en los informes; ARMv7 y dispositivos físicos siguen pendientes.

Los comandos se ejecutan desde la raíz del proyecto en el Mac. El identificador de emulador `emulator-5554`, el NDK y las rutas temporales son los del laboratorio y pueden ser distintos en otra máquina. Las pruebas con Frida se dirigen exclusivamente a la app del laboratorio y requieren el entorno temporal documentado en [F04](../fundamentals/F04.md).
