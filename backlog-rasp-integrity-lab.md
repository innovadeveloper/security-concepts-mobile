# Backlog de aprendizaje — Runtime Integrity Lab

**Versión:** 1.0 | **Plataforma:** Flutter / Android ARM64 | **Host:** macOS Apple Silicon M1

## 1. Objetivo y alcance

Construir desde una aplicación Flutter vacía un laboratorio reproducible de integridad de código nativo. Demostrar primero que una función propia puede ser instrumentada y que su comportamiento puede cambiar; después implementar verificaciones y repetir los mismos experimentos para medir la detección de hooks al inicio y durante el uso.

El laboratorio se limita a aplicaciones y librerías propias. No requiere analizar SDK comerciales. Root, protección del verificador, atestación remota y WebSocket de producción quedan fuera de esta primera versión. El dispositivo de pruebas puede estar rooteado para facilitar la instrumentación, sin convertir root en un criterio de detección.

## 2. Lineamientos para el agente

- Ejecutar un fundamento a la vez. No avanzar sin aprobación del usuario y evidencia de aceptación.
- Antes de modificar código, explicar el concepto, los archivos afectados y el experimento previsto.
- Mantener clases y módulos pequeños, nombres descriptivos y responsabilidades separadas.
- No introducir dependencias sin justificar su necesidad. Registrar versiones reales, no asumirlas.
- Separar el código vulnerable de prueba, el verificador y la interfaz Flutter.
- No implementar cierre automático de la app hasta validar falsos positivos; inicialmente registrar resultados.
- Conservar las pruebas anteriores como regresiones. No marcar tareas completadas sin evidencia.
- Documentar comandos, salidas, limitaciones y decisiones en `docs/`.
- No utilizar secretos reales, datos de producción ni aplicaciones de terceros.

## 3. Arquitectura objetivo

```mermaid
flowchart TD
    UI[Flutter: panel de laboratorio] --> FFI[Dart FFI]
    FFI --> T[libtarget.so: funciones de prueba]
    FFI --> I[libintegrity.so: verificador]
    I --> T
    R[Referencia de compilación] --> I
    I --> L[Resultados y métricas]
    H[Instrumentación de laboratorio] --> T
```

```text
runtime-integrity-lab/
├── lib/
│   ├── main.dart
│   ├── features/lab/
│   └── native_bindings/
├── android/app/src/main/cpp/
│   ├── CMakeLists.txt
│   ├── target/
│   ├── integrity/
│   └── include/
├── tools/
│   ├── build/
│   └── lab/
├── test/
├── integration_test/
└── docs/
    ├── fundamentals/
    ├── evidence/
    └── decisions/
```

La estructura es una propuesta inicial; crear directorios y archivos solo cuando su fundamento los necesite.

## 4. Roadmap y backlog

### F01 — Entorno y aplicación vacía

**Objetivo:** disponer de un entorno reproducible en Mac M1.

**Estado:** F01 revisado y aprobado por el usuario. Evidencias en `docs/fundamentals/F01.md`.

- [x] F01.01 Verificar `uname -m`, Flutter, Dart, Java, Android SDK, ADB y `flutter doctor -v`.
- [x] F01.02 Instalar o seleccionar NDK y CMake mediante SDK Manager; fijar versiones compatibles con Gradle.
- [x] F01.03 Crear un proyecto Flutter nuevo y un repositorio Git (se reutilizó el repositorio existente).
- [x] F01.04 Configurar un emulador Android ARM64 y/o dispositivo físico autorizado. Verificar ABI con `adb shell getprop ro.product.cpu.abi`.
- [x] F01.05 Ejecutar la aplicación vacía y registrar el procedimiento de compilación debug y release.
- [x] F01.06 Verificar disponibilidad de las herramientas LLVM del NDK y de la instrumentación de laboratorio; registrar versiones de cliente y servidor si corresponde.

F01.02: NDK `28.2.13676358` y CMake `3.22.1` existentes y fijados en Gradle; las compilaciones de la app vacía pasan. La compilación de código C++ queda pendiente de F02.

**Entregable:** app vacía ejecutable y `docs/fundamentals/F01.md` con inventario de versiones y comandos.

**Aceptación:** compilación reproducible y ejecución en al menos un dispositivo ARM64. No confundir binarios Mach-O de macOS con ELF de Android.

### F02 — C++, NDK, CMake y Dart FFI

**Objetivo:** comprender el recorrido Flutter → código nativo.

**Estado:** F02 revisado y aprobado por el usuario. Evidencias en `docs/fundamentals/F02.md`.

- [x] F02.01 Estudiar ABI, símbolos exportados, `extern "C"`, punteros y tipos FFI.
- [x] F02.02 Crear `libtarget.so` con una función determinista `calculate_value(int32_t)` y una segunda función de control.
- [x] F02.03 Configurar CMake y empaquetado Android para `arm64-v8a`.
- [x] F02.04 Crear bindings Dart en un archivo independiente.
- [x] F02.05 Crear una pantalla mínima para ingresar un valor, ejecutar la función y visualizar el resultado.
- [x] F02.06 Agregar pruebas de resultados conocidos; evitar desbordamientos en entradas de prueba.

**Entregable:** librería propia y panel Flutter funcional.

**Aceptación:** para entrada 5, la función de ejemplo `value * 2 + 10` devuelve 20; el resultado es reproducible en debug y release.

### F03 — Procesos, memoria virtual y ELF

**Objetivo:** comprender cómo se representa la librería en disco y memoria.

**Estado:** F03 revisado y aprobado por el usuario. Evidencias en `docs/fundamentals/F03.md`.

- [x] F03.01 Estudiar procesos, espacio de direcciones, páginas, permisos R/W/X y ASLR.
- [x] F03.02 Inspeccionar el ELF propio con `llvm-readelf -h -S -l`, `llvm-nm` y `llvm-objdump -d`.
- [x] F03.03 Diferenciar secciones `.text`, `.rodata`, `.data`, `.bss`, `.got`, `.plt` y segmentos `PT_LOAD`.
- [x] F03.04 Estudiar dirección virtual, offset de archivo, base de carga y relocaciones.
- [x] F03.05 Documentar los mapas de memoria del proceso propio y relacionarlos con los segmentos ELF.
- [x] F03.06 Comparar dos ejecuciones para observar ASLR sin confundir cambios de dirección con cambios de contenido.

**Entregable:** mapa anotado del ELF y su representación en memoria.

**Aceptación:** explicar qué región contiene código ejecutable, qué regiones pueden cambiar legítimamente y por qué no se debe comparar toda la memoria indiscriminadamente.

### F04 — Línea base vulnerable e instrumentación controlada

**Objetivo:** demostrar la vulnerabilidad antes de implementar controles.

**Estado:** F04 revisado y aprobado por el usuario. Evidencias en `docs/fundamentals/F04.md`.

- [x] F04.01 Estudiar conceptualmente hooks nativos, trampolines y redirección del flujo.
- [x] F04.02 Registrar el comportamiento y desensamblado original de la función propia.
- [x] F04.03 Realizar un experimento autorizado de instrumentación sobre `libtarget.so` para observar llamadas y modificar un resultado de prueba.
- [x] F04.04 Comparar las evidencias de ejecución normal, instrumentación sin modificación de la región objetivo e instrumentación que altera la región.
- [x] F04.05 Repetir el experimento antes de la primera operación y durante el uso de la aplicación.
- [x] F04.06 Conservar evidencias y procedimiento de restauración del entorno.

**Entregable:** informe de vulnerabilidad reproducible sobre la app propia, sin verificador activo.

**Aceptación:** demostrar un cambio de comportamiento no detectado por la app inicial. Distinguir observación de llamadas, modificación de retorno y modificación efectiva del código.

### F05 — Referencias de integridad y checksums

**Objetivo:** comprender cómo comparar una región con una referencia confiable.

**Estado:** F05 revisado y aprobado por el usuario. Evidencias en `docs/fundamentals/F05.md`.

- [x] F05.01 Estudiar hashes criptográficos, SHA-256 y vectores de prueba.
- [x] F05.02 Crear `libintegrity.so` con una primera prueba sobre buffers de datos controlados.
- [x] F05.03 Validar igualdad, modificación de un byte, entrada inválida y errores de lectura.
- [x] F05.04 Diseñar una referencia generada a partir del artefacto final de compilación, asociada a ABI y versión.
- [x] F05.05 Documentar por qué una referencia capturada al arrancar puede aceptar modificaciones previas.

**Entregable:** módulo de comparación probado y formato documentado de referencia.

**Aceptación:** detectar modificaciones de buffers y distinguir `MATCH`, `MISMATCH` y `ERROR`; no tratar un error como integridad correcta.

### F06 — Integridad de funciones nativas

**Objetivo:** verificar una región de código de la librería propia.

**Estado:** F06 revisado y aprobado por el usuario. En F06, release devolvía `ERROR` por no tener referencia; la ampliación posterior se documenta en F10. Evidencias y límites en `docs/fundamentals/F06.md`.

- [x] F06.01 Seleccionar una función de prueba y documentar su rango de código verificable mediante el artefacto ELF final.
- [x] F06.02 Estudiar límites de símbolos, alineación ARM64, optimización y diferencias entre builds.
- [x] F06.03 Integrar la comprobación de integridad de la región seleccionada en `libintegrity.so`.
- [x] F06.04 Exponer resultados a Flutter mediante FFI y mostrar estado, versión y duración de la comprobación.
- [x] F06.05 Repetir los experimentos de F04 y comparar resultados antes y después de la protección.

**Entregable:** verificador de una función propia con evidencias comparativas.

**Aceptación:** una modificación efectiva dentro de la región supervisada produce `MISMATCH`; la ejecución normal produce `MATCH`. Una modificación fuera de cobertura no debe presentarse como detectada.

### F07 — Integridad de segmentos ejecutables ELF

**Objetivo:** ampliar la cobertura más allá de una función.

**Estado:** F07 revisado y aprobado por el usuario. Evidencias y límites en `docs/fundamentals/F07.md`.

- [x] F07.01 Estudiar program headers y segmentos ejecutables `PT_LOAD`.
- [x] F07.02 Definir regiones verificables y documentar exclusiones justificadas por relocaciones u otras modificaciones legítimas.
- [x] F07.03 Ampliar el módulo para verificar regiones ejecutables de `libtarget.so` con referencias específicas de build.
- [x] F07.04 Validar rangos y errores de acceso sin provocar lecturas inválidas.
- [x] F07.05 Comparar cobertura y costo con la verificación de una sola función.

**Entregable:** informe de cobertura por región y resultados de regresión.

**Aceptación:** detectar alteraciones de prueba dentro de las regiones cubiertas y mantener resultados estables en ejecuciones normales de la misma versión.

### F08 — GOT, PLT e integridad de referencias

**Objetivo:** comprender redirecciones que no necesariamente modifican `.text`.

**Estado:** implementación y experimentos debug ARM64 realizados y aprobados para continuar. Evidencias y límites en `docs/fundamentals/F08.md`.

- [x] F08.01 Estudiar resolución dinámica de símbolos, GOT, PLT, relocaciones y RELRO.
- [x] F08.02 Identificar referencias externas de la librería propia mediante herramientas ELF.
- [x] F08.03 Diseñar comprobaciones de consistencia de referencias y destinos esperados en el laboratorio.
- [x] F08.04 Validar el comportamiento normal frente a cambios de dirección legítimos y escenarios controlados de referencia alterada.
- [x] F08.05 Documentar diferencias entre integridad de código, integridad de referencias y CFI.

**Entregable:** módulo experimental de integridad de referencias y matriz de cobertura.

**Aceptación:** distinguir alteraciones de referencias de modificaciones de instrucciones; registrar escenarios no cubiertos.

### F09 — Verificación durante el ciclo de vida Flutter

**Objetivo:** comprobar integridad al inicio y durante el uso.

**Estado:** implementación y validación experimental completadas y aprobadas para continuar. Evidencia y límites en `docs/fundamentals/F09.md`. La cancelación no garantiza interrumpir una llamada nativa síncrona ya iniciada.

- [x] F09.01 Integrar comprobación inicial, comprobación manual y reevaluación al volver del segundo plano.
- [x] F09.02 Incorporar comprobaciones periódicas experimentales con frecuencia configurable.
- [x] F09.03 Simular una operación sensible local y verificar integridad antes de permitirla.
- [x] F09.04 Gestionar ciclo de vida, concurrencia, cancelación y errores sin bloquear la UI.
- [x] F09.05 Medir latencia, consumo y tiempo de detección para distintos intervalos.
- [x] F09.06 Incorporar una respuesta de laboratorio: registro y bloqueo de la operación de prueba ante alteración confirmada.

**Entregable:** panel Flutter con historial de comprobaciones y métricas.

**Aceptación:** detectar cambios persistentes en regiones cubiertas tanto antes de la primera comprobación como durante la ejecución; documentar la ventana de detección y las limitaciones de muestreo.

### F10 — Validación comparativa y cierre del laboratorio

**Objetivo:** demostrar experimentalmente qué protege el sistema y qué no.

**Estado:** en curso. Matriz y resultados parciales en `docs/fundamentals/F10.md`; debug y release ARM64 tienen referencias separadas. Se observó detección y restauración para un hook de prueba en release; faltan ampliar la matriz e identificar incompatibilidad en ejecución.

- [~] F10.01 Ejecutar la matriz completa en versión vulnerable y protegida. Avance parcial: CP02 probó adjunción Frida de solo lectura en release; sigue pendiente la matriz completa y el hook de observación sin cambio persistente de bytes.
- [ ] F10.02 Repetir pruebas en debug y release, con reinicios y sesiones prolongadas.
- [ ] F10.03 Medir falsos positivos, falsos negativos, cobertura y tiempos de detección. Parcial: resumen reproducible de 60 comprobaciones normales y duraciones en `docs/fundamentals/F10.md`; falta ampliar escenarios, muestras y dispositivos para estimar tasas.
- [x] F10.04 Documentar resultados reales, no solo resultados esperados.
- [x] F10.05 Preparar una interfaz reutilizable y documentar cómo integrar el módulo en otra app Flutter.
- [x] F10.06 Revisar riesgos residuales y preparar un backlog separado de endurecimiento, root y backend.
- [x] F10.07 Validar automáticamente las referencias del APK debug ARM64 durante `assembleDebug`; probar coincidencia y rechazo de referencias desactualizadas.
- [ ] F10.08 Diseñar identificación explícita de referencia incompatible en ejecución, sin confundirla con modificación de memoria. Comparación experimental separada validada en caso normal debug ARM64; faltan CP08, errores, release y asociación robusta del ELF cargado. Ver `docs/diseno-identidad-referencias.md`.
- [x] F10.09 Generar y validar referencias separadas para release ARM64 y comprobar el caso normal en Android.
- [x] F10.10 Comprobar en release una alteración controlada de la función propia, la respuesta de la operación local y la restauración.

**Entregable:** informe final, código modular, pruebas y guía de reproducción.

**Aceptación:** cada afirmación de detección tiene evidencia reproducible; no se declara equivalencia con un SDK comercial sin pruebas comparativas.

## 5. Matriz mínima de experimentos

| ID | Escenario | Sin protección | Con protección (esperado) |
|---|---|---|---|
| CP01 | Ejecución normal | Funciona | MATCH |
| CP02 | Instrumentación sin cambio en región cubierta | Funciona | MATCH |
| CP03 | Hook que modifica código cubierto | Cambio no detectado | MISMATCH |
| CP04 | Modificación antes de primera comprobación | Cambio no detectado | MISMATCH |
| CP05 | Modificación persistente durante el uso | Cambio no detectado | MISMATCH en comprobación posterior |
| CP06 | Modificación fuera de cobertura | No detectada | No garantizado |
| CP07 | Reinicio sin instrumentación | Funciona | MATCH |
| CP08 | Referencia de otra versión/ABI | No aplica | ERROR o incompatibilidad explícita |
| CP09 | Ejecución prolongada normal | Funciona | Sin falsos positivos observados |
| CP10 | Reanudación desde segundo plano | Funciona | Reevaluación registrada |
| CP11 | Referencia nativa alterada sin cambio en código | No detectada | Según cobertura F08 |
| CP12 | Error de lectura o referencia ausente | No aplica | ERROR, nunca MATCH |

Registrar por ejecución: fecha, commit, ABI, versión Android, tipo de build, escenario, resultado esperado, resultado real, duración, evidencia y observaciones.

## 6. Definición de terminado por fundamento

- [ ] Conceptos explicados y comprendidos.
- [ ] Código compilado y ejecutado en el entorno objetivo.
- [ ] Pruebas y evidencias registradas.
- [ ] Limitaciones y decisiones documentadas.
- [ ] Commit independiente y revisión del usuario.

## 7. Referencias de estudio

- Android NDK: https://developer.android.com/ndk
- Flutter FFI: https://docs.flutter.dev/platform-integration/bindings-native-code
- OWASP Runtime Integrity Verification: https://mas.owasp.org/MASTG-KNOW-0032/
- DetectFrida (referencia de investigación): https://github.com/darvincisec/DetectFrida
- LLVM: https://llvm.org/docs/CommandGuide/

## 8. Instrucción inicial para el agente

> Lee este backlog completo. Trabaja únicamente F01. Primero inspecciona mi entorno macOS M1 sin asumir versiones ni instalar componentes automáticamente. Propón los comandos necesarios, explica qué valida cada uno y solicita aprobación antes de cambios de entorno. Crea la app Flutter vacía cuando corresponda. Documenta evidencias y detente al finalizar F01 para revisar juntos el siguiente fundamento. No implementes todavía detectores ni módulos de integridad.
