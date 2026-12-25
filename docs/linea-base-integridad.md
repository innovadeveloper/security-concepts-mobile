# Línea base experimental: memoria nativa y hooks

## Objetivo y alcance

Esta línea base permite ensayar la app propia en Android ARM64 y comparar observaciones normales frente a modificaciones controladas de memoria. Es una base de laboratorio, no una certificación ni una equivalencia con un SDK comercial. Las referencias corresponden a los ELF debug y release generados por este proyecto; una app distinta necesita generar y validar las suyas.

## Señales actuales

| Señal | Qué observa | Evidencia |
| --- | --- | --- |
| Función | Bytes referenciados de `calculate_value` en memoria. | En el ensayo del hook, `MISMATCH`; al retirarlo, `MATCH`. [F06](fundamentals/F06.md), [release](fundamentals/F10.md). |
| Segmento | Segmento ejecutable referenciado de `libtarget.so`. | Se detectaron cambios en `calculate_value` y en `control_value`, en ensayos separados. [F07](fundamentals/F07.md). |
| GOT | Tres referencias seleccionadas a destinos esperados. | La alteración de una entrada produjo `MATCH/MATCH/MISMATCH`. [F08](fundamentals/F08.md). |
| Identidad del archivo | Resumen del ELF identificado por la ruta informada por el cargador frente a la referencia incorporada. | Caso normal debug en emulador: `COINCIDE`, separado de los controles de memoria. Es experimental: [diseño y límites](diseno-identidad-referencias.md). |

La identidad coincidente del archivo no prueba autenticidad ni garantiza que las páginas en memoria estén intactas. `MISMATCH` indica diferencia en una región o referencia comprobada, no identifica por sí solo Frida ni la intención del usuario. `ERROR` o `INDETERMINADO` indican que no se obtuvo una comprobación válida.

## Resultados de referencia

- App vulnerable: entrada 5 produjo 20 normalmente y 777 en una prueba de sustitución del retorno, sin detección por esa versión. [F04](fundamentals/F04.md).
- Hook de observación sobre la función propia en release: `MATCH/MATCH/MATCH` antes, `MISMATCH/MISMATCH/MATCH` durante y `MATCH/MATCH/MATCH` después de retirarlo. La operación local simulada se bloqueó durante el cambio y después se permitió. [F10](fundamentals/F10.md).
- Agente de solo lectura, sin instalar hook en la función: bytes muestreados sin cambio y `MATCH/MATCH/MATCH` en la captura de release. No acredita todas las técnicas de observación ni todos los instantes de la ventana. [Registro](evidence/F10/cp02-release-agent-log.txt).
- Ejecución normal debug de cinco minutos: 60 comprobaciones periódicas `MATCH/MATCH/MATCH`. Una sola sesión no estima la tasa de falsos positivos entre usuarios. [Registro](evidence/F10/sesion-debug-log.txt).
- Tiempos de detección de un cambio persistente en debug: 504 ms con intervalo de 1 s y 2479 ms con intervalo de 5 s, una observación de cada uno; no son garantías de latencia. [F09](fundamentals/F09.md).

## Interpretación y próximos ensayos

La comprobación periódica puede perder un cambio transitorio entre muestras. Las referencias y el verificador residen en el mismo proceso; una modificación fuera de las regiones cubiertas puede pasar inadvertida. Las comprobaciones no son atómicas con la operación posterior. Los ensayos en un solo emulador no permiten anticipar todos los comportamientos de fabricantes y versiones de Android.

F10.08 sigue abierta: ensayar referencia incompatible y errores en ejecución, release, APK dividido y biblioteca extraída; reforzar la asociación de la biblioteca cargada con el archivo. F10.03 sigue abierta: ampliar sesiones normales y escenarios de alteración y después observar dispositivos reales por modelo, versión de Android y ABI. `arm64-v8a` es la única ABI de esta línea base; ARMv7 aún no está validada.

Para un piloto de una app real, mantener la detección en observación sin bloqueo, proteger la privacidad y medir tanto las señales por separado como fallos y rendimiento. El bloqueo de operación en el panel actual es una simulación de laboratorio, no una política validada para usuarios.
