# Política propuesta de TLS y pins para la CA privada

## Alcance

El entorno controlado usa una CA privada como ancla de confianza. Cada cliente TLS debe validar la cadena hasta esa CA, la vigencia y el nombre DNS del servidor; después comprueba el pin configurado para ese dominio. El certificado del servidor debe contener el nombre correspondiente en Subject Alternative Name. Un `TrustManager` que acepta todos los certificados o un verificador de hostname que acepta cualquier nombre no cumple esta política.

La biblioteca de negocio aportará una política por dominio; la comprobación debe ejecutarse dentro de cada cliente TLS que establezca la conexión. El prototipo actual todavía no carga políticas, no verifica firmas ni aplica pinning. Los dos archivos nativos siguen siendo stubs.

## Política inicial y rotación

Cada entrada identifica el dominio DNS exacto y contiene al menos dos hashes SHA-256 de claves públicas SPKI distintas: un pin activo y otro de respaldo. El respaldo solo servirá si el servidor presenta una cadena válida para ese dominio que contenga la clave correspondiente. No se admiten comodines en la primera versión. Un dominio sin política explícita produce un error de configuración; no cae a trust-all.

La política inicial y la clave pública que verifica actualizaciones se entregan con la aplicación por variante. El servidor mantiene fuera de la aplicación la clave privada de firma. Un documento actualizado y firmado incluirá versión de esquema, identificador de política, número de versión creciente, fechas de validez y lista de dominios y pins. Se validarán firma, límites de tamaño, sintaxis, duplicados, algoritmo admitido, vigencia y versión antes de guardar y activar atómicamente el documento. Un fallo de descarga o de verificación conserva la última política válida si aún está vigente; si no queda una política válida, la conexión protegida falla y se muestra un error recuperable.

La protección frente a retroceso y fechas manipuladas necesita diseño y pruebas específicos: el almacenamiento local y el reloj del dispositivo no son raíces de confianza contra un dispositivo comprometido. La firma se verificará con una implementación de plataforma o biblioteca mantenida, sin implementar primitivas criptográficas propias. La política firmada protege su distribución, pero no garantiza que un cliente instrumentado la aplique.

Para rotar, primero se distribuye la nueva clave de respaldo, se confirma adopción suficiente y luego se cambia la clave del servidor. Tras el cambio se publica un nuevo respaldo y se conserva el anterior durante una ventana de transición. La rotación de la propia CA exige distribuir previamente la nueva ancla y cubrir el solapamiento; los pins no sustituyen esa operación. Definir una vía de recuperación y los periodos concretos antes del piloto.

## Integración y pruebas pendientes

- HTTPS Dart, clientes Android y MQTT/TLS necesitan adaptadores propios o una integración explícita con sus clientes de red. La biblioteca nativa no intercepta ni protege automáticamente esos stacks.
- Usar una CA y certificados de prueba creados para el laboratorio. Ejercitar cadena confiable, CA incorrecta, hostname incorrecto, certificado vencido, pin incorrecto, rotación y configuración alterada, vencida o antigua.
- Acordar formato firmado, algoritmo de firma soportado desde Android 10, distribución de anclas, recuperación, reloj y ciclo de vida de conexiones existentes antes de activar actualizaciones dinámicas.
- Proteger regiones del verificador nativo es una señal complementaria; no demuestra que una conexión haya aplicado la política.
