# F03 y F04: de una biblioteca a un hook

## Objetivo

Entender dónde existen las instrucciones de una función nativa y qué observamos cuando instrumentamos nuestra app. Al terminar podrás explicar por qué comprobar solo el resultado de una función no equivale a comprobar la integridad de sus instrucciones.

## Teoría: disco y memoria

`libtarget.so` es una biblioteca ELF compilada desde C++. El APK contiene el archivo; al abrir la app, Android mapea sus segmentos en el espacio de direcciones del proceso. El contenido visible en memoria puede diferir del archivo aun cuando el APK no haya cambiado.

| Término | Función en este laboratorio |
| --- | --- |
| ELF | Formato de la biblioteca Android; describe código, datos y cómo cargar sus segmentos. |
| `.text` | Sección que suele contener instrucciones; su organización exacta depende del ELF. |
| `PT_LOAD` | Segmento descrito por el ELF para su carga, con permisos y tamaños. |
| Dirección virtual | Ubicación que usa el proceso; no es una posición fija en la RAM física. |
| ASLR | Puede cambiar la base de carga entre ejecuciones. Una dirección distinta no implica bytes distintos. |
| `/proc/<PID>/maps` | Describe mapeos y permisos del proceso; por sí solo no compara su contenido. |

```text
Archivo dentro del APK                  Proceso de la app
libtarget.so                           mapa ejecutable
  calculate_value  ---- carga ---->      calculate_value en memoria
  control_value                         control_value en memoria
```

En F03 se calcularon ubicaciones a partir del ELF y los mapas; **no se compararon bytes de memoria**. El APK observado almacenaba la biblioteca sin compresión y el mapa mostraba `base.apk`, no necesariamente el nombre de la biblioteca. Para localizar su entrada se comparó el offset del ZIP con los mapeos; procedimiento y resultados completos en [F03](../fundamentals/F03.md).

### Práctica: reconocer el ELF

```sh
flutter build apk --debug --no-pub
unzip -p build/app/outputs/flutter-apk/app-debug.apk lib/arm64-v8a/libtarget.so > /tmp/libtarget-guia.so
NDK_BIN="$HOME/Library/Android/sdk/ndk/28.2.13676358/toolchains/llvm/prebuilt/darwin-x86_64/bin"
"$NDK_BIN/llvm-readelf" -h -S -l /tmp/libtarget-guia.so
"$NDK_BIN/llvm-nm" -D --defined-only /tmp/libtarget-guia.so
"$NDK_BIN/llvm-objdump" -d /tmp/libtarget-guia.so
adb devices
```

`readelf` describe cabeceras y segmentos; `nm` localiza símbolos; `objdump` muestra instrucciones. El NDK y el ELF extraído deben corresponder a tu instalación y compilación. Las direcciones históricas de F03 no son constantes para todas las versiones.

## Teoría: qué es Frida y qué es un hook

Frida es una herramienta de instrumentación dinámica. En este laboratorio se conecta temporalmente al proceso propio y ejecuta un agente JavaScript. Un hook puede observar argumentos y retornos o cambiar el comportamiento. Algunos hooks inline modifican instrucciones de la función en memoria para redirigir su ejecución; no todos los mecanismos de instrumentación alteran la misma región.

Ejemplo de nuestra función `calculate_value(5)`:

| Situación | Resultado | Qué sabemos |
| --- | --- | --- |
| Normal | `20` | La función de ejemplo calcula `5 * 2 + 10`. |
| Hook de observación ensayado | `20` | El resultado no cambió; aun así, el hook de ese ensayo sí modificó instrucciones medidas. |
| Sustitución controlada en F04 | `777` | La app vulnerable recibió un valor distinto sin un verificador de integridad activo. |

## Práctica: leer el experimento sin ejecutarlo primero

1. Abre [el agente F04](../../tools/lab/f04_observe.js). Localiza `Process.getModuleByName`: selecciona nuestra biblioteca cargada.
2. `getExportByName` localiza nuestra función exportada. `readByteArray(32)` toma una muestra de bytes de su dirección en memoria.
3. En modo `sample`, el agente solo muestra muestras y no instala `Interceptor`. En `observe`, instala un hook que registra entrada y salida. En `replace`, el experimento de F04 sustituye el resultado de prueba.
4. El [controlador Python](../../tools/lab/f04_observe.py) se adjunta al proceso de la app propia durante 40 segundos y desconecta el agente. El servidor y el dispositivo deben estar preparados según [F04](../fundamentals/F04.md); sus rutas temporales no son instalaciones portables.

La evidencia de antes, durante y después está en [resultados F04](../evidence/F04/results.txt), [pantalla normal](../evidence/F04/baseline-debug.png) y [resultado sustituido](../evidence/F04/replace-during.png). El ensayo demuestra la vulnerabilidad de aquella versión, no que toda instrumentación produzca el mismo cambio. La siguiente guía explica cómo comparar instrucciones con una referencia.

## F03 explicado paso a paso: ¿cómo conectamos disco y memoria?

Imagina una aplicación instalada cuyo paquete contiene una biblioteca nativa. Al tocar «Calcular», Dart no interpreta el C++: llama mediante FFI a una función que Android ya cargó dentro del proceso. Para investigar esa función necesitamos responder cuatro preguntas distintas:

| Pregunta | Dónde buscamos | Qué obtenemos |
| --- | --- | --- |
| ¿Qué archivo se distribuyó? | APK generado | El ELF `libtarget.so` de una ABI concreta. |
| ¿Qué funciones declara? | Tabla de símbolos del ELF | Nombres y direcciones relativas de símbolos exportados. |
| ¿Qué segmentos se cargan? | Cabeceras de programa del ELF | Rangos y permisos previstos de los segmentos. |
| ¿Dónde están los mapeos ahora? | `/proc/PID/maps` | Direcciones virtuales y archivo que respalda cada mapa. |

La dirección que muestra `nm` para `calculate_value` es relativa a la imagen ELF. Cuando la biblioteca se carga, el sistema escoge una ubicación. El razonamiento conceptual es `dirección de ejecución = base de carga + dirección ELF`. Si la base cambia en el siguiente arranque, la dirección absoluta también cambia. Eso es coherente con ASLR y **no es un indicador de hook por sí solo**.

### Lectura guiada del resultado histórico

En el ELF documentado en F03, `nm` mostró `calculate_value` en `0x6d0` y `control_value` en `0x774`. Esas cifras nos permitieron ubicarlas en el archivo concreto; no son valores que debas copiar al código de una compilación posterior. El primer segmento ejecutable tenía 2032 bytes e incluía ambas funciones. En otra variante los tamaños y desplazamientos pueden cambiar.

En el registro de mapas de F03, el archivo visible fue `base.apk`. Esto ocurre porque Android puede mapear directamente desde el paquete una entrada nativa almacenada sin compresión. Por eso, buscar únicamente la cadena `libtarget.so` en `maps` puede devolver una lista vacía aunque la biblioteca esté cargada. El [procedimiento de F03](../fundamentals/F03.md) explica cómo calcular el desplazamiento de la entrada ZIP y relacionarlo con el mapa.

Una tabla de mapas nos dice **dónde y con qué permisos se mapea una región**. No nos dice que los bytes actuales coincidan con el ELF. Para esa pregunta necesitamos una lectura de contenido y una referencia; es lo que desarrollamos en F05–F07.

### Preguntas de comprobación de F03

- Si la dirección absoluta cambia entre dos arranques, ¿ya hay un hook? **No**. Puede haber cambiado la base por ASLR.
- Si `maps` muestra `base.apk`, ¿significa que no se cargó `libtarget.so`? **No**. Puede estar mapeada desde una entrada del APK.
- Si `readelf` muestra un segmento ejecutable, ¿hemos verificado su memoria? **No**. Hemos identificado una región candidata para una comparación posterior.

## F04 explicado paso a paso: qué hace cada pieza

En este laboratorio intervienen cuatro piezas. La **app** es el proceso que queremos observar; `libtarget.so` contiene la función de ejemplo. El **servidor de Frida** corre temporalmente en el emulador autorizado. El **controlador Python** en el Mac localiza el proceso y crea una sesión. El **agente JavaScript** se ejecuta dentro de esa sesión y obtiene la función para observarla.

```text
Mac: controlador Python
       | conexión al emulador
       v
servidor temporal -> proceso de nuestra app
                       | agente JavaScript
                       v
                   calculate_value
```

### Secuencia de una prueba de observación

1. La app carga `libtarget.so` y queda disponible la función `calculate_value`.
2. El controlador busca el PID del paquete del laboratorio y se conecta a ese proceso concreto.
3. El agente toma una muestra de 32 bytes del inicio de la función y la etiqueta como `before`.
4. En el modo `observe`, el agente instala un interceptor y toma otra muestra, `ready`.
5. Al pulsar «Calcular», el agente registra entrada y retorno. El retorno observado en F04 siguió siendo `20` para entrada `5`.
6. Después de la ventana de la prueba, el agente se descarga y la sesión se desconecta. Una nueva pulsación comprueba el comportamiento restaurado.

En F04, los primeros cuatro bytes de la muestra cambiaron tanto en `observe` como en `replace`. Esto se observó para esa combinación de Frida, función y build. **No convierte el número de bytes en una regla general**. La lectura de 32 bytes tampoco garantiza que el resto de la biblioteca esté intacto.

### Diferenciar tres acciones

- **`sample`:** carga un agente y lee bytes. No intercepta llamadas. Es útil para preguntar si la mera presencia del agente altera esa muestra.
- **`observe`:** intercepta para registrar una llamada. En el ensayo mantuvo el resultado `20`, pero modificó bytes de la entrada de la función.
- **`replace`:** durante la prueba controlada entrega `777` en lugar del retorno original. Demuestra que un resultado puede alterarse sin que la versión vulnerable lo advierta.

Los tres modos son diferentes: «no cambió el resultado» no implica «no cambió el código», y «cambiaron bytes» no explica por sí solo quién los cambió. Revisa [la tabla y la limpieza de F04](../fundamentals/F04.md) antes de repetir cualquier experimento. Tras una prueba, comprueba una nueva operación sin agente y restaura el servidor temporal y ADB según ese documento.

### Preguntas de comprobación de F04

- ¿Por qué se compara antes y después de instalar el interceptor? Para conocer si **esa técnica** alteró la muestra, además de saber qué pasó con el retorno.
- ¿Puede una función devolver `20` y estar instrumentada? Sí: eso sucedió con `observe`.
- ¿Detectaba algo la app vulnerable F04? No tenía el verificador añadido en fases posteriores.
