# F08 y F09: referencias y comprobación durante el uso

## Objetivo

Comprender que una redirección también puede afectar referencias a funciones, y aprender cuándo se ejecutan los controles en Flutter. Una comparación puntual describe únicamente lo observado en ese momento.

## Teoría: GOT y PLT

Cuando una biblioteca llama funciones externas, el enlazador dinámico resuelve referencias que pueden almacenarse en la GOT. La PLT participa en el mecanismo de llamada. Como ASLR cambia direcciones entre ejecuciones, comparar un puntero contra una dirección absoluta guardada de otra sesión puede ser incorrecto.

En F08 se comprueban **tres entradas concretas** de nuestra biblioteca. El verificador lee los punteros, resuelve los símbolos esperados y examina sus destinos en la ejecución actual. No comprueba todos los punteros del proceso ni implementa una protección general del flujo de control. [Descripción técnica y relocaciones](../fundamentals/F08.md).

```text
libtarget.so -> entrada GOT -> destino esperado en libc.so
                    |
                    +-> un destino distinto puede producir MISMATCH
```

Ejemplo observado en la prueba controlada de F08:

| Estado | Función | Segmento | Referencias |
| --- | --- | --- | --- |
| Normal | MATCH | MATCH | MATCH |
| Una entrada GOT alterada | MATCH | MATCH | MISMATCH |
| Referencia y permisos restaurados | MATCH | MATCH | MATCH |

Los destinos normales pueden variar con la versión de Android, el enlazador y las dependencias. El caso observado no demuestra que cada diferencia de GOT sea maliciosa. [Registro F08](../evidence/F08/results.txt).

## F09: cuándo se ejecuta

El controlador [integrity_controller.dart](../../lib/features/lab/integrity_controller.dart) solicita las tres verificaciones en un isolate. Registra motivo, fecha, estados y duración conjunta. Se ejecutan tras el primer frame, al pedirlas manualmente, al reanudar y, si se configura, periódicamente cada 1, 5 o 15 segundos.

```text
Inicio / reanudación / temporizador / botón
                     |
                     v
          función + segmento + GOT
                     |
                     v
              historial del panel
```

La operación local de prueba solicita una comprobación nueva: si los tres controles dan `MATCH`, se permite; si hay `MISMATCH` o no se puede comprobar, se bloquea esa operación simulada. No es una decisión de producción validada. Hay una ventana entre la comprobación y la operación; un cambio breve entre muestras puede no observarse.

### Ejemplo de lectura

`MISMATCH / MISMATCH / MATCH` significa: la función cubierta difiere, el segmento cubierto difiere y las tres referencias GOT comprobadas coinciden. Es compatible con el hook de observación que instalamos en el ensayo release, pero el texto por sí solo no identifica Frida.

En una medición debug se observaron 504 ms y 2479 ms hasta el primer `MISMATCH` con intervalos de 1 y 5 segundos respectivamente. Cada cifra corresponde a un ensayo individual, no a un máximo garantizado. [Registro y límites F09](../fundamentals/F09.md).

## Práctica con el panel

1. Ejecuta la app normal propia y confirma que el historial muestre el inicio y sus tres resultados.
2. Selecciona la periodicidad desde el panel y observa el historial. Cambiar a segundo plano detiene el temporizador; al volver se solicita otra comprobación.
3. Usa la operación local y observa la decisión y el resultado que la precedió.
4. Para estudiar el ensayo controlado ya realizado, revisa [la captura bloqueada](../evidence/F10/release-hook-bloqueada.png), [la restaurada](../evidence/F10/release-hook-restaurada.png) y [su registro](../evidence/F10/release-hook-log.txt). El agente [f09_persistent.js](../../tools/lab/f09_persistent.js) instala el hook de observación propio; [f09_persistent.py](../../tools/lab/f09_persistent.py) administra la sesión temporal.

Para reproducir la instrumentación utiliza el procedimiento específico y la limpieza de [F09](../fundamentals/F09.md), solo en el emulador y paquete propios. Tras pruebas de integración, vuelve a compilar e instalar el APK normal: abrir directamente un APK generado para `flutter test` puede mostrar la pantalla del ejecutor de pruebas.

## F08 paso a paso: por qué comprobar destinos y no direcciones fijas

Supongamos que `libtarget.so` necesita llamar a una función proporcionada por `libc.so`. Nuestra biblioteca contiene referencias que ayudan a llegar a esa implementación. Durante la carga, Android resuelve dónde está disponible el destino en ese proceso.

```text
Ejecución A: entrada GOT -> destino de libc en dirección A
Ejecución B: entrada GOT -> destino de libc en dirección B
```

Si ASLR hace que libc cambie de ubicación, A y B pueden ser diferentes aunque ambas ejecuciones sean normales. Una referencia fija que guarde la dirección de A podría alertar equivocadamente en B. En F08 se resuelve el destino esperado **en la ejecución actual** y se comprueba la entrada seleccionada frente a ese destino. Este método también tiene límites: depende del proveedor, de la resolución de símbolos y de que el propio verificador no esté alterado.

### Las tres entradas que se estudiaron

El artefacto debug histórico tenía entradas para `__cxa_finalize`, `__cxa_atexit` y `__register_atfork`. No necesitas memorizar estos nombres para comprender la idea: son tres referencias específicas que el generador [generate_f08_reference.py](../../tools/build/generate_f08_reference.py) identificó en ese ELF. Otra biblioteca o compilación puede necesitar una selección y validación diferentes.

El experimento alteró temporalmente **una** entrada bajo control del laboratorio y luego la restauró. Los verificadores de instrucciones continuaron en `MATCH`, mientras el de referencias produjo `MISMATCH`. Esto permite observar una clase de cambio diferente a modificar directamente el comienzo de una función.

### ¿Es lo mismo GOT que CFI?

No. Comprobar unas entradas concretas pregunta si esos valores y destinos coinciden con lo previsto en el instante de lectura. **CFI**, integridad del flujo de control, designa una familia más amplia de mecanismos que restringen transferencias de ejecución según una política. F08 no comprueba todos los saltos o llamadas de la aplicación y no debe presentarse como una implementación completa de CFI.

### Qué mirar en el código

1. [reference_integrity.cpp](../../android/app/src/main/cpp/integrity/reference_integrity.cpp): localiza la biblioteca objetivo y comprueba las entradas previstas.
2. [generate_f08_reference.py](../../tools/build/generate_f08_reference.py): deriva las referencias esperadas del ELF del APK.
3. [f08_compare.py](../../tools/lab/f08_compare.py) y [f08_compare.js](../../tools/lab/f08_compare.js): ejecutan la inspección y el caso controlado sobre el laboratorio propio.
4. [Resultados F08](../evidence/F08/results.txt): muestran qué se registró al cambiar y restaurar la entrada.

Al leer los archivos, busca primero nombres de funciones y resultados; no necesitas comprender cada llamada del enlazador para seguir el experimento.

## F09 paso a paso: de un botón a una decisión de prueba

En fases anteriores una comprobación podía hacerse bajo petición. F09 introduce el ciclo de vida de la app para que el laboratorio pueda obtener observaciones durante su uso:

| Momento | Por qué se comprueba | Límite |
| --- | --- | --- |
| Inicio, después del primer frame | Obtener un estado inicial tras cargar la app. | No demuestra qué ocurrió antes de la primera comprobación. |
| Botón manual | Permitir una inspección solicitada por el operador. | El resultado puede quedar desactualizado después. |
| Reanudación | Obtener un estado nuevo al volver a primer plano. | No observa de forma continua todo lo ocurrido mientras estaba pausada. |
| Periódica | Tomar muestras durante una sesión activa. | Un cambio entre dos muestras puede pasar desapercibido. |
| Operación local simulada | Pedir un resultado nuevo antes de decidir si se permite. | Existe tiempo entre la lectura y la operación; no es una transacción atómica. |

### Qué ocurre cuando pulsas «Ejecutar operación local»

1. Flutter solicita un conjunto de comprobaciones al controlador.
2. El trabajo se ejecuta en un isolate, para evitar realizar las verificaciones directamente en el hilo de interfaz.
3. Se reciben los tres estados y la duración del conjunto. Si no hay un resultado válido, el caso se trata como error o no disponible.
4. El controlador agrega el resultado al historial y aplica la regla de la **operación simulada**: tres `MATCH` permiten continuar; un `MISMATCH`, `ERROR` o cancelación bloquea esa operación.
5. La pantalla presenta tanto los estados como el mensaje de la operación. No se cierra la aplicación ni se envía una transacción real.

Este comportamiento es útil para aprender dónde se aplicaría una política. Para usuarios reales, aún no sabemos si bloquear por cualquiera de estas señales sería aceptable: primero necesitamos estudiar ruido, errores y dispositivos.

### ¿Qué significa una latencia de detección?

En los ensayos F09 se midió el tiempo desde que se instaló un cambio persistente hasta que quedó registrado el primer `MISMATCH`. Si el intervalo configurado es de cinco segundos, el cambio puede ocurrir en cualquier punto entre dos verificaciones. La planificación del sistema, una comprobación anterior aún activa o el paso a segundo plano también afectan el momento observado.

Las cifras 504 ms y 2479 ms fueron una observación por escenario. No son límites máximos ni aseguran que un hook que aparece y desaparece sea detectado. [Detalles de tiempos y consumo F09](../fundamentals/F09.md).

### Preguntas de comprobación de F08–F09

- Si los bytes de la función coinciden, ¿puede fallar GOT? Sí; el experimento de F08 mostró precisamente esa combinación.
- Si reinicio y cambia la dirección de libc, ¿debo declarar un hook? No; ASLR es una explicación normal que debe considerarse.
- Si una comprobación periódica da `MATCH`, ¿la app está garantizada como íntegra hasta la siguiente? No; el resultado es una observación puntual.
- ¿El bloqueo del panel ya representa la política recomendada para mis usuarios? No; es una simulación mientras se estudian los falsos positivos.
