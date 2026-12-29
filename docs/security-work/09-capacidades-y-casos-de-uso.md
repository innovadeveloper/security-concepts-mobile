# 09 — Capacidades de seguridad y casos de uso

Referencia consolidada de todo lo que ofrece el SDK. Para el diseño de contratos ver [02](02-contrato-y-reglas.md); para evidencias de laboratorio ver [07](07-evidencias.md); para el pipeline ver [05](05-pipeline-y-distribucion.md).

---

## 1. Mapa de capacidades

```
adjoe Security SDK
│
├── A. Señales de entorno          collectSignals()
│   ├── A1  PACKAGE_IDENTITY       firmante y paquete
│   ├── A2  ROOT_SU_PATH           artefactos su en disco
│   ├── A3  ANDROID_DEBUG_BUILD    Build.TYPE
│   ├── A4  TRACER_PID             /proc/self/status
│   ├── A5  FRIDA_MODULE_MARKERS   rutas /proc/self/maps
│   ├── A6  WRITABLE_EXEC_MAPPINGS rwxp anónimos en maps   ← nuevo build-004
│   ├── A7  PRIVATE_EXEC_MEMFD     /memfd: privados exec   ← nuevo build-004
│   ├── A8  EMULATOR_BUILD_MARKERS Build props
│   ├── A9  ACTIVE_NETWORK_VPN     ConnectivityManager
│   ├── A10 ACTIVE_NETWORK_PROXY   ConnectivityManager
│   └── A11 DEFAULT_HTTP_PROXY     System proxy
│
├── B. Integridad de código         verifyIntegrity()
│   ├── B1  FUNCTION_CODE (F06)    SHA-256 función clave vs ELF referencia
│   ├── B2  EXECUTABLE_SEGMENTS (F07) SHA-256 segmentos PT_LOAD ejecutables
│   └── B3  GOT_REFERENCES (F08)   punteros JUMP_SLOT vs libc en memoria
│
├── C. TLS nativo con pinning       verifyNativeTls() / enforceStartupPinning()
│   ├── C1  CA privada compilada    cadena, vigencia, hostname, SNI
│   ├── C2  Pin SPKI SHA-256        hoja, 2–8 pins distintos por dominio
│   └── C3  Política remota firmada Ed25519, anti-retroceso, pre-verificación
│
└── D. Gate de arranque             enforceStartupPinning()
    ├── D1  CONTINUE                política OK y TLS verificado
    ├── D2  CLOSE_ACTIVITY          cualquier fallo de pin/CA/política
    └── D3  NOTIFY_APP              NETWORK_ERROR con startupGate=NOTIFY_APP
```

---

## 2. Capacidades detalladas

### A. Señales de entorno

Todas retornan `DETECTED / CLEAR / ERROR / UNAVAILABLE` con `observability` y `observation`. Una sola llamada `collectSignals()` recoge todas en paralelo desde un hilo de trabajo.

| ID | Qué observa | Fuente | Confianza | Gap conocido |
|---|---|---|---|---|
| A1 `PACKAGE_IDENTITY` | Firmante SHA-256 y nombre de paquete | PackageManager | Media | Variantes y rotación de firma |
| A2 `ROOT_SU_PATH` | `lstat` en 4 rutas de `su` | lstat nativo | Media | **Magisk DenyList → CLEAR** |
| A3 `ANDROID_DEBUG_BUILD` | `Build.TYPE` | Build API | Media | No prueba root |
| A4 `TRACER_PID` | `TracerPid` en `/proc/self/status` | Nativo | Media | **Frida no deja ptrace** |
| A5 `FRIDA_MODULE_MARKERS` | Rutas frida/gadget en `/proc/self/maps` | /proc nativo | Media-alta | **hluda renombra el agente → CLEAR** |
| A6 `WRITABLE_EXEC_MAPPINGS` | Regiones `rwxp` anónimas | /proc nativo | Alta | Proceso limpio = 0; inyectores ≥ 3 |
| A7 `PRIVATE_EXEC_MEMFD` | `/memfd:*` privado+exec sin jit-cache | /proc nativo | Alta | ART usa memfd compartido; Frida privado |
| A8 `EMULATOR_BUILD_MARKERS` | Props de emulador (`SDK_MODEL`, etc.) | Build API | Media | Props falsificables |
| A9 `ACTIVE_NETWORK_VPN` | Transporte VPN en red activa | ConnectivityManager | Alta | Split tunneling |
| A10 `ACTIVE_NETWORK_PROXY` | Proxy HTTP en red activa | ConnectivityManager | Alta | Proxy transparente invisible |
| A11 `DEFAULT_HTTP_PROXY` | Proxy predeterminado de la app | System | Alta | Correlaciona con A10 |

### B. Integridad de código

Lee regiones de `libadjoe_protection.so` en memoria con `process_vm_readv` y compara contra SHA-256 derivados del ELF exacto del build. Sin referencias compiladas devuelve `UNAVAILABLE`, nunca `MATCH`.

| Check | Detecta | No detecta |
|---|---|---|
| F06 `FUNCTION_CODE` | Parche inline en `security_check_tracer_pid` | Hooks en otras funciones no cubiertas |
| F07 `EXECUTABLE_SEGMENTS` | Cualquier byte alterado en segmentos `PT_LOAD` ejecutables | Cambios en secciones no ejecutables |
| F08 `GOT_REFERENCES` | Redirección de `clock_gettime` u `open` vía GOT | PLT hooks en funciones no cubiertas |

Los tres juntos detectan: Frida attach con escritura en memoria (`EXECUTABLE_SEGMENTS` MISMATCH), GOT hooks, parches de función. **Un atacante puede falsear la respuesta mediante hook de `integrity_compare_sha256` → el backend necesita desafío propio (SW-501).**

### C. TLS nativo con pinning

OpenSSL 3.5.10 compilado estáticamente en `libadjoe_protection.so`. No usa el truststore del sistema ni `HttpsURLConnection`.

- Conexión TCP no bloqueante, timeout 5 s por socket.
- TLS ≥ 1.2, SNI obligatorio, `SSL_set1_host`.
- Verificación: cadena CA → vigencia → hostname (SAN) → pin SPKI SHA-256.
- **WireGuard u otro VPN que no enrute el host del endpoint → `NETWORK_ERROR`** (observado en laboratorio).

### D. Gate de arranque

Combina C + política remota firmada. Se llama **una vez en `initState`** antes de habilitar login, pagos u operaciones sensibles.

Flujo: descarga y verifica política → comprueba TLS vivo con alias → decide acción.

---

## 3. Diagramas de secuencia

### 3.1 Gate de arranque — camino feliz

```mermaid
sequenceDiagram
    autonumber
    participant App as App (Flutter/Kotlin)
    participant Plugin as Plugin / SecuritySdk
    participant Native as libadjoe_protection.so
    participant Store as noBackupFilesDir
    participant API as Endpoint de política

    App->>Plugin: enforceStartupPinning("PAYMENTS_API")
    Plugin->>Plugin: hilo de trabajo
    Plugin->>Native: storeUpdate(dir)
    Native->>API: GET /security/pins (TLS + CA + pins compilados)
    API-->>Native: {payloadBase64, signatureBase64}
    Native->>Native: verifica firma Ed25519
    Native->>Native: versión, vigencia, aliases/hosts, pins válidos
    Native->>API: handshake con CA+pins RECIBIDOS (pre-verificación)
    API-->>Native: TLS OK
    Native->>Store: signed-policy.json (atómico)
    Native-->>Plugin: 0 (OK)
    Plugin->>Native: verifyStoredAlias(dir, "PAYMENTS_API")
    Native->>Store: lee y valida policy
    Native->>API: handshake TLS en vivo
    API-->>Native: OK
    Native-->>Plugin: 0 (OK)
    Plugin-->>App: {status: ALLOWED, action: CONTINUE}
    App->>App: habilita operaciones protegidas
```

### 3.2 Gate de arranque — sin red, NOTIFY_APP

```mermaid
sequenceDiagram
    autonumber
    participant App as App
    participant Plugin as Plugin / SecuritySdk
    participant Native as libadjoe_protection.so
    participant Store as noBackupFilesDir

    App->>Plugin: enforceStartupPinning("PAYMENTS_API")
    Plugin->>Native: storeUpdate(dir)
    Native-->>Plugin: 1 (NETWORK_ERROR)
    Plugin->>Native: verifyStoredAlias(dir, "PAYMENTS_API")
    Native->>Store: lee policy guardada
    Note over Native: handshake TLS falla por red
    Native-->>Plugin: 1 (NETWORK_ERROR)
    Plugin->>Plugin: kStartupNetworkErrorAction == 1 → NOTIFY_APP
    Plugin-->>App: {status: BLOCKED, reasonCode: NETWORK_ERROR, action: NOTIFY_APP}
    App->>App: muestra aviso "Sin conexión" + botón Reintentar
    Note over App: NO inicia operaciones protegidas
```

### 3.3 Gate de arranque — pin incorrecto / política inválida → cierre

```mermaid
sequenceDiagram
    autonumber
    participant App as App
    participant Plugin as Plugin / SecuritySdk
    participant Native as libadjoe_protection.so
    participant API as Endpoint

    App->>Plugin: enforceStartupPinning("PAYMENTS_API")
    Plugin->>Native: storeUpdate(dir)
    Native->>API: GET /security/pins
    API-->>Native: sobre con pins incorrectos
    Native->>API: handshake con pins recibidos
    API-->>Native: fallo TLS (pin mismatch)
    Native-->>Plugin: 13 (POLICY_PINS_UNVERIFIED) — no guarda nada
    Plugin->>Native: verifyStoredAlias(dir, "PAYMENTS_API")
    Native-->>Plugin: 2 (POLICY_INVALID / no hay policy válida)
    Plugin->>Plugin: status != ALLOWED, action != NOTIFY_APP → closeActivity = true
    Plugin->>App: finishAffinity()
    Note over App: tarea cerrada
```

### 3.4 Recolección de señales — flujo completo

```mermaid
sequenceDiagram
    autonumber
    participant App as App
    participant SDK as SecuritySdk (hilo worker)
    participant Kotlin as Kotlin checks
    participant Native as libadjoe_protection.so
    participant OS as Android OS

    App->>SDK: collectSignals()
    SDK->>Kotlin: checkPackageIdentity()
    Kotlin->>OS: PackageManager.getPackageInfo(GET_SIGNING_CERTIFICATES)
    OS-->>Kotlin: signers SHA-256
    Kotlin-->>SDK: PACKAGE_IDENTITY result

    SDK->>Kotlin: checkSuArtifacts()
    Kotlin->>OS: lstat x4 rutas su
    OS-->>Kotlin: presente / ausente
    Kotlin-->>SDK: ROOT_SU_PATH result

    SDK->>Native: readMapsSignals() → countMapsSignals()
    Native->>OS: open /proc/self/maps
    OS-->>Native: líneas del mapa de memoria
    Note over Native: una sola pasada, límite 4 MiB
    Native-->>SDK: MapsCounters{moduleMarkers, writableExec, privateExecMemfd}

    SDK->>SDK: checkModuleMarkers(maps)
    SDK->>SDK: checkWritableExecMappings(maps)
    SDK->>SDK: checkPrivateExecMemfd(maps)

    SDK->>Native: readTracerPid()
    Native->>OS: /proc/self/status TracerPid
    OS-->>Native: valor
    Native-->>SDK: TRACER_PID result

    SDK->>SDK: checkBuildType(), checkEmulator()
    SDK->>OS: ConnectivityManager VPN/proxy checks
    OS-->>SDK: network context

    SDK-->>App: {schemaVersion:1, checks:[...todos los resultados...]}
```

### 3.5 Verificación de integridad F06–F08

```mermaid
sequenceDiagram
    autonumber
    participant App as App
    participant SDK as SecuritySdk
    participant IntLib as libadjoe_integrity.so
    participant ProtLib as libadjoe_protection.so (en memoria)
    participant Libc as libc.so (en memoria)

    App->>SDK: verifyIntegrity()
    SDK->>IntLib: integrityChecksNative()

    IntLib->>IntLib: dl_iterate_phdr → localiza libadjoe_protection.so
    IntLib->>ProtLib: process_vm_readv función security_check_tracer_pid
    ProtLib-->>IntLib: bytes de función
    IntLib->>IntLib: SHA-256 → compara con referencia F06
    IntLib-->>SDK: F06 MATCH / MISMATCH

    IntLib->>ProtLib: process_vm_readv cada PT_LOAD ejecutable
    ProtLib-->>IntLib: bytes de segmento
    IntLib->>IntLib: SHA-256 → compara con referencia F07
    IntLib-->>SDK: F07 MATCH / MISMATCH

    IntLib->>ProtLib: lee slot GOT clock_gettime
    IntLib->>Libc: resuelve símbolo clock_gettime
    Libc-->>IntLib: dirección esperada
    IntLib->>IntLib: compara puntero GOT vs símbolo
    IntLib-->>SDK: F08 MATCH / MISMATCH

    SDK-->>App: {status: MATCH/MISMATCH, checks:[F06,F07,F08], durationMs}
```

### 3.6 Señales anti-Frida: cobertura por vector

```mermaid
sequenceDiagram
    autonumber
    participant Attacker as Atacante
    participant Frida as frida-server / hluda / spawn
    participant Process as Proceso app
    participant SDK as collectSignals()

    Attacker->>Frida: conectar / spawn
    Frida->>Process: inyecta agente en memoria
    Note over Process: crea rwxp anónimos + /memfd: privado

    Process->>SDK: collectSignals()
    SDK->>SDK: countMapsSignals() — una pasada /proc/self/maps

    alt frida-server estándar
        SDK-->>Process: FRIDA_MODULE_MARKERS DETECTED (ruta frida-agent)
        SDK-->>Process: WRITABLE_EXEC_MAPPINGS DETECTED (≥3 rwxp)
        SDK-->>Process: PRIVATE_EXEC_MEMFD DETECTED (≥3 memfd privados)
    else hluda (agente renombrado)
        SDK-->>Process: FRIDA_MODULE_MARKERS CLEAR (nombre ocultado)
        SDK-->>Process: WRITABLE_EXEC_MAPPINGS DETECTED (≥3 rwxp)
        SDK-->>Process: PRIVATE_EXEC_MEMFD DETECTED (≥3 memfd privados)
    else spawn mode
        SDK-->>Process: FRIDA_MODULE_MARKERS DETECTED (7)
        SDK-->>Process: WRITABLE_EXEC_MAPPINGS DETECTED (5)
        SDK-->>Process: PRIVATE_EXEC_MEMFD DETECTED (7)
    end

    Note over SDK: proceso limpio → 0/0/0 en las tres señales
```

### 3.7 Rotación de CA y pins

```mermaid
sequenceDiagram
    autonumber
    participant Ops as Operaciones
    participant Endpoint as Endpoint /security/pins
    participant SDK as SDK instalado
    participant Server as Servidor backend

    Note over Ops: Fase 1: publicar política con pin actual + pin nuevo
    Ops->>Endpoint: POST nueva versión con {pin_actual, pin_nuevo}
    SDK->>Endpoint: GET política (TLS con pin_actual)
    Endpoint-->>SDK: versión N+1 con ambos pins
    SDK->>Endpoint: handshake pre-verificación con pin_nuevo
    Endpoint-->>SDK: OK (el servidor ya tiene el nuevo cert)
    SDK->>SDK: guarda policy N+1

    Note over Ops: Fase 2: esperar adopción (% instalaciones con N+1)
    Note over Ops: Fase 3: rotar certificado en servidor
    Ops->>Server: deploy nuevo certificado

    Note over Ops: Fase 4: publicar política retirando pin viejo
    Ops->>Endpoint: versión N+2 con solo {pin_nuevo}
    SDK->>Endpoint: GET política (TLS con pin_nuevo)
    Endpoint-->>SDK: versión N+2
    SDK->>SDK: guarda policy N+2
```

---

## 4. Tabla de amenazas y cobertura

| Amenaza | Señales que detectan | Señales que no bastan | Mitigación complementaria |
|---|---|---|---|
| Frida estándar (attach/spawn) | A5 + A6 + A7 + B1-B3 | A4 (no ptrace) | Backend con desafío SW-501 |
| hluda / Frida parchado | **A6 + A7** (A5 evadido) | A4 | Backend con desafío |
| Magisk root sin DenyList | A2 | — | Correlacionar con A3, A8 |
| Magisk root + DenyList | A3 (debug build) | **A2 → CLEAR** | SW-208: mountinfo, Play Integrity |
| Emulador / AVD | A3 + A8 | A2 (su puede no existir) | Política de canal |
| APK reempaquetado con Gadget | A1 (firma diferente) + B1-B3 | — | Firmante esperado en config |
| VPN / proxy MITM | A9 + A10 + A11 + TLS nativo | — | Pin SPKI impide MITM con otra CA |
| Falsificación de resultados (E5) | — (cliente) | Todas | **SW-501: desafío en backend** |
| Zygisk con módulo custom | A6 + A7 si usa Frida | Hooks C directos (LSPlant) | SW-208 (pendiente) |

---

## 5. Casos de uso por tipo de app

### 5.1 App de pagos / banca (caso principal)

```
Inicio de sesión → enforceStartupPinning() obligatorio
Antes de pago   → collectSignals() + verifyIntegrity() → enviar al backend
Backend         → evalúa signals, decide ALLOW / STEP_UP / DENY
Resultado       → muestra operación o pide autenticación adicional
```

Señales clave: A5+A6+A7 (Frida), A2 (root), B1-B3 (integridad ELF), C (TLS).

### 5.2 App con contenido protegido (DRM ligero)

```
Carga de contenido → collectSignals() → si A6/A7 DETECTED bloquear descarga
                   → verifyIntegrity() → si MISMATCH denegar reproducción
```

### 5.3 App de QA / testing interno

```
Gate con startupGate.onNetworkError = NOTIFY_APP (no cierra en red inestable)
collectSignals() — registrar A3 (debug) y A8 (emulador) como contexto esperado
verifyIntegrity() — UNAVAILABLE esperado en debug sin referencias
```

### 5.4 App nativa Android (sin Flutter)

```kotlin
val sdk = SecuritySdk(context)
val gate = sdk.enforceStartupPinning("PAYMENTS_API")
if (gate["action"] != "CONTINUE") return
val signals = sdk.collectSignals()
val integrity = sdk.verifyIntegrity()
// enviar signals + integrity al backend
```

---

## 6. Lo que el SDK NO hace

| Límite | Alternativa |
|---|---|
| No protege stacks HTTP de Dart/OkHttp/WebView automáticamente | Configurar NetworkSecurityConfig + pinning por stack (SW-601) |
| No es detección continua; solo en el instante del check | Llamar en `onResume` y antes de operaciones sensibles (SW-401) |
| No atesta resultados (E5: falsificables por hook) | Desafío de sesión en backend (SW-501) |
| No cubre Zygisk con hooks C directos (LSPlant) | SW-208 pendiente |
| No cubre Gadget embebido sin reempaquetar (raro, necesita root) | A1 + B1-B3 cubren el caso reempaquetado |
| No tiene anti-retroceso tras borrar datos / reinstalar | SW-310 pendiente |
