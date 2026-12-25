# F05 a F07: comprobar función y segmento

## Objetivo

Aprender cómo se genera una referencia para una compilación y cómo se comparan regiones seleccionadas de memoria. La pregunta es: ¿el contenido que estamos observando coincide con lo esperado para este artefacto?

## Teoría: referencias y SHA-256

Un resumen SHA-256 representa el contenido de entrada mediante 32 bytes. Para esta práctica se calcula un resumen de una región del ELF de referencia y, en ejecución, otro del rango correspondiente en memoria. Si difieren, el verificador informa `MISMATCH`.

```text
ELF final de una compilación  -> región seleccionada -> resumen esperado
Memoria del proceso          -> la misma región     -> resumen observado
                                             comparar -> MATCH / MISMATCH
```

`ERROR` es un tercer resultado necesario: por ejemplo, no hay referencia soportada, no se encontró la biblioteca o falló una lectura. Un error no se convierte en `MATCH`. El resumen no es secreto ni autentica por sí solo el archivo; si la referencia o el verificador se manipulan, la comparación también puede ser engañada.

La referencia no debe capturarse simplemente al arrancar: si una modificación ya estaba presente, se podría aceptar como normal. En el laboratorio se deriva de un ELF empaquetado de la variante correspondiente, se revisa y se valida contra el APK final. Los detalles de generación y su límite están en [F05](../fundamentals/F05.md) y [referencias por variante](../referencias-por-variante.md).

## F06: una función

La comprobación F06 localiza `libtarget.so`, calcula la dirección de `calculate_value` a partir de la carga y la dirección relativa del ELF, y compara el rango definido por su referencia. En el build debug histórico de F06 se cubrieron 124 bytes; en el release observado en F10, la función tenía 28 bytes. Son tamaños de esos artefactos, no constantes universales.

Ejemplo: si el hook cambia bytes dentro de la función, este control puede pasar de `MATCH` a `MISMATCH`. Si una alteración ocurre fuera de ese rango, F06 no tiene por qué observarla. Su lectura directa también tiene límites de seguridad de acceso descritos en [F06](../fundamentals/F06.md).

## F07: un segmento ejecutable

F07 amplía el rango a los segmentos ejecutables previstos por su referencia. Valida metadatos y copia el rango mediante `process_vm_readv` antes de comparar. Errores de metadatos o de lectura producen `ERROR`. No debe compararse toda la memoria indiscriminadamente: algunas regiones contienen datos, punteros o relocaciones que pueden cambiar legítimamente.

En el experimento debug se modificó otra función, `control_value`:

```text
Función calculate_value  -> MATCH       (fuera del rango F06 alterado)
Segmento ejecutable      -> MISMATCH    (sí contiene la función modificada)
```

La función está dentro del segmento: sus coberturas se solapan y no se suman como si fueran áreas independientes. F07 no cubre toda la app ni protege automáticamente al propio verificador. [Resultados y procedimiento](../fundamentals/F07.md).

## Práctica: comprobar la referencia de build

```sh
flutter build apk --debug --no-pub
python3 tools/build/verify_debug_references.py build/app/outputs/apk/debug/app-debug.apk --variant debug
```

El verificador genera referencias temporales desde el ELF del APK y las compara con los encabezados del proyecto. Si falla, investiga primero si cambió el ELF, la variante o la ABI; un APK anterior o intermedio puede seguir en `build`. No regeneres una referencia solo para silenciar el fallo. Para release consulta [el procedimiento de referencias](../referencias-por-variante.md).

En la pantalla del laboratorio, `Verificar integridad`, `Verificar segmentos` y `Verificar referencias` solicitan el conjunto de controles; la duración mostrada es del conjunto. [Captura normal F06](../evidence/F06/normal.png), [captura con discrepancia](../evidence/F06/mismatch.png) y [resultados F07](../evidence/F07/results.txt).

## F05 paso a paso: primero comparar datos conocidos

Antes de leer instrucciones de una biblioteca, F05 ensaya la comparación con datos pequeños y conocidos. La biblioteca `libintegrity.so` recibe un buffer, su longitud y un resumen esperado. Para calcular SHA-256 usa `MessageDigest` de Android a través de JNI; no se creó un algoritmo criptográfico propio para este proyecto.

| Prueba conceptual | Entrada observada | Referencia | Resultado |
| --- | --- | --- | --- |
| Datos iguales | bytes de `abc` | resumen conocido de `abc` | `MATCH` |
| Un byte diferente | por ejemplo `bbc` | resumen de `abc` | `MISMATCH` |
| Entrada inválida | buffer o longitud inválidos | referencia disponible | `ERROR` |

En las pruebas se usan los códigos nativos `0`, `1` y `2` para `MATCH`, `MISMATCH` y `ERROR`. El servicio de Flutter presenta estados con nombres. El punto de aprendizaje es que una diferencia de contenido y una lectura fallida son situaciones distintas; ambas deben mantenerse visibles.

### ¿Por qué la procedencia de la referencia importa?

Imagina que al arrancar tomamos como «original» todo lo que encontramos ya en memoria. Si una modificación ocurrió antes de esa captura, la referencia podría incorporar esa modificación. Por eso F06 y F07 parten de un artefacto de build revisado. Aun así, una referencia guardada dentro de la app tampoco es una raíz de confianza: un adversario con control del proceso podría afectar la referencia o el verificador.

## F06 paso a paso: de un símbolo a una comprobación

1. El generador [generate_f06_reference.py](../../tools/build/generate_f06_reference.py) abre el APK y extrae el ELF ARM64 propio.
2. Busca el símbolo `calculate_value`, su dirección y su tamaño. Revisa que el rango pertenezca a un segmento ejecutable y aplica restricciones de relocaciones para este experimento.
3. Calcula el resumen de los bytes del rango y genera un encabezado para la variante seleccionada. También registra un resumen del ELF completo como identidad esperada.
4. Al ejecutar, [target_integrity.cpp](../../android/app/src/main/cpp/integrity/target_integrity.cpp) localiza la biblioteca cargada y calcula dónde debería estar el rango en esa ejecución.
5. El comparador calcula el resumen observado y produce un resultado. Flutter lo muestra con la referencia y duración conjunta.

Una analogía útil: la referencia es la ficha de una página concreta de un libro, no la ficha de toda la biblioteca. Si se altera otra página, comprobar solamente la primera no tiene por qué detectarlo. Si cambia la edición, también necesitamos revisar si seguimos usando la ficha correcta.

### Comparación con el caso F04

| Escenario | ¿Cambió el resultado de la función? | ¿Cambió la región medida? | Control F06 en el ensayo |
| --- | --- | --- | --- |
| Normal | No | No se observó cambio | `MATCH` |
| Agente de muestra | No interceptaba llamadas | No en la muestra examinada | `MATCH` |
| Hook de observación | No; 5 siguió dando 20 | Sí, en esa prueba | `MISMATCH` |
| Hook con reemplazo | Sí; se entregó 777 | Sí, en esa prueba | `MISMATCH` |

La tabla no dice que todos los hooks necesariamente cambien esa función. Dice qué ocurrió con los mecanismos y artefactos específicos de [F06](../fundamentals/F06.md).

## F07 paso a paso: ampliar sin leer toda la RAM

Una función puede llamar a otras funciones, y alguien podría modificar una segunda función sin tocar la primera. Por eso F07 amplía la comparación al segmento ejecutable seleccionado. El generador [generate_f07_reference.py](../../tools/build/generate_f07_reference.py) deriva sus límites y resumen del ELF; [segment_integrity.cpp](../../android/app/src/main/cpp/integrity/segment_integrity.cpp) localiza y valida el segmento en ejecución.

El caso `control_value` ayuda a entenderlo: al cambiar esa función, F06 seguía observando la región intacta de `calculate_value`, por lo que dio `MATCH`. F07 observó que algo dentro del segmento más amplio difería y dio `MISMATCH`. Ninguna de las dos salidas dice automáticamente qué función fue modificada o quién la modificó.

F07 copia la región con una llamada del sistema que puede devolver error si la lectura no es posible. Esto mejora la gestión de ciertos errores de lectura frente a dereferenciar un puntero inválido, pero no garantiza una instantánea atómica si los bytes cambian durante la copia. F06 conserva limitaciones propias de lectura descritas en su informe.

### Preguntas de comprobación de F05–F07

- ¿Por qué comparar hashes en lugar de una dirección? La dirección identifica una ubicación; el resumen describe el contenido de un rango.
- ¿Por qué generar referencias separadas por build? La optimización, la ABI o la compilación pueden cambiar instrucciones y límites legítimamente.
- ¿Qué puede afirmar `MATCH` de F06? Que el rango observado coincidió con esa referencia en ese instante, si la comprobación se ejecutó correctamente.
- ¿Qué puede afirmar `MISMATCH` de F07? Que el contenido medido difirió; para atribuir una causa se necesita más evidencia.
