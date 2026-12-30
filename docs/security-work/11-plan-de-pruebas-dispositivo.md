# 11 — Plan de pruebas en dispositivo (bloques A–D)

Conjunto de pruebas reproducible para validar, sobre un APK que integra la librería, que las señales de entorno (A), la integridad de código (B), el TLS con pinning (C) y el gate de arranque (D) funcionan. Es el procedimiento ejecutado el 30/12/2026 sobre el build API 24; los resultados de esa corrida están en [07](07-evidencias.md). Para compilar la librería ver [10](10-guia-build-e-integracion.md); para las herramientas de laboratorio ver [06](06-guia-laboratorio.md).

> **Laboratorio, no certificación.** Cada `CLEAR`/`MATCH` describe solo lo observado por un check en ese instante. Un dispositivo rooteado con instrumentación es un entorno de prueba autorizado por ti, no una medida de la seguridad en producción. Las alteraciones y la inyección se hacen contra **tu propio APK en tu propio equipo**.

---

## 1. Qué se prueba

| Bloque | Check | Señal de que funciona |
|---|---|---|
| A1 | `PACKAGE_IDENTITY` | `CLEAR` con paquete+firma esperados; `DETECTED` si se re-firma con otra clave |
| A2 | `ROOT_SU_PATH` | `DETECTED` en equipo con `su`; `CLEAR` sin él |
| A3 | `ANDROID_DEBUG_BUILD` | `DETECTED` en `userdebug`/`eng`; `CLEAR` en `user` |
| A4 | `TRACER_PID` | `CLEAR` → `DETECTED` con un trazador `ptrace` real → `CLEAR` al soltar |
| A5 | `FRIDA_MODULE_MARKERS` | `CLEAR` → `DETECTED` con frida-server estándar → `CLEAR` |
| A6 | `WRITABLE_EXEC_MAPPINGS` | `DETECTED` con Frida (incluye Frida parchado tipo *hluda*) |
| A7 | `PRIVATE_EXEC_MEMFD` | `DETECTED` con Frida en modo *attach*/*spawn* |
| A8 | `EMULATOR_BUILD_MARKERS` | `DETECTED` en emulador; `CLEAR` en equipo físico |
| A9–A11 | VPN / proxy | `DETECTED` con VPN o proxy activos; `CLEAR` sin ellos |
| B1 | `FUNCTION_CODE` (F06) | base `MATCH`; byte de función alterado → `MISMATCH`; restaurado → `MATCH` |
| B2 | `EXECUTABLE_SEGMENTS` (F07) | base `MATCH`; byte de segmento alterado → `MISMATCH`; restaurado → `MATCH` |
| B3 | `GOT_REFERENCES` (F08) | base `MATCH`; slot GOT desviado → `MISMATCH`; restaurado → `MATCH` |
| C1/C2 | TLS nativo | pin válido `PIN_MATCH`; pin distinto `PIN_MISMATCH`; CA distinta `TLS_OR_CERTIFICATE_ERROR` |
| D1 | Gate | online y política OK → `ALLOWED` / `action=CONTINUE` |
| D2 | Gate | fallo de pin/CA/política → `BLOCKED` / `action=CLOSE_ACTIVITY` |
| D3 | Gate | sin red y build `NOTIFY_APP` → `BLOCKED/NETWORK_ERROR` / `action=NOTIFY_APP` |

---

## 2. Requisitos

### 2.1 Build bajo prueba

Las referencias de integridad y la política embebida deben ser **del mismo build** que el APK. Antes de empezar:

- El APK/AAR y su directorio de evidencia (`references/generated/release`, `references-armv7/...`, `embedded_policy.h`) salen de la misma corrida de `build_adjoe_example.py` (ver [10 §5](10-guia-build-e-integracion.md)).
- Para probar el gate online de verdad (D1) la clave de firma embebida debe coincidir con la que firma la política servida por el endpoint. Si no coincide, el gate dará `SIGNATURE_INVALID`: usa un build cuya clave corresponda, o siembra una política válida (ver [06](06-guia-laboratorio.md)).
- Para D3 el build debe tener `kStartupNetworkErrorAction=1` (`startupGate.onNetworkError: NOTIFY_APP` en el manifiesto). Con `CLOSE_APP` el gate cierra en vez de notificar.

### 2.2 Inventario de archivos (dónde está cada cosa)

Las pruebas usan tres grupos de archivos: los que **ya existen en el repositorio**, los que viven **en el dispositivo** bajo `/data/local/tmp`, y los que **tú creas** en una carpeta del host. Esta tabla los lista todos; las secciones 2.3–2.5 explican cómo obtener los que falten.

| Archivo | Ubicación | Origen |
|---|---|---|
| `adjoe_integrity_device_tamper.py` + `.js` | repo: `tools/lab/` | ya en el repositorio (bloque B) |
| `ptrace_tracer.c` | repo: `tools/lab/` | ya en el repositorio (se compila, §2.3) |
| `frida-server` | dispositivo: `/data/local/tmp/frida-server` | descarga de GitHub (§2.3) |
| `hluda-server` (frida parchado) | dispositivo: `/data/local/tmp/hluda-server` | lo parcheas tú con Frida-Patcher, o fork prebuild; opcional (§2.3c) |
| `tracer` | dispositivo: `/data/local/tmp/tracer` | compilado de `ptrace_tracer.c` (§2.3) |
| cliente Frida (host) | `pip`/venv del host | `pip install` (§2.4) |
| `dev-run.sh`, `hold.py`, actividad *watch* | host: `~/adjoe-lab/testkit/` | **los creas tú** (§3) |
| CA de laboratorio y pines | del endpoint o de tu política | §7 y [06](06-guia-laboratorio.md) |

> En el equipo usado el 30/12 los tres binarios **ya estaban** en `/data/local/tmp` (`frida-server` 17.31.1, `hluda-server` 16.1.11, `tracer`) de sesiones previas. Si reutilizas ese mismo equipo, comprueba con `adb shell 'ls -l /data/local/tmp/'` antes de volver a descargar nada.

### 2.3 Binarios del dispositivo

Equipo rooteado y autorizado (el del 30/12: Samsung A05 SM-A055M, Android 15/API 35, Magisk, ABI `arm64-v8a`). Todos los binarios van a `/data/local/tmp` (escribible por `shell`, no requiere root para copiar).

**a) `frida-server`** — motor de instrumentación. Debe ser de la **misma versión mayor y menor** que el cliente Frida del host (§2.4) y de la **ABI del equipo** (`adb shell getprop ro.product.cpu.abilist`).

```sh
# 1. Averigua la versión del cliente del host (la usas abajo):
python3 -c "import frida; print(frida.__version__)"      # p. ej. 17.31.1
# 2. Descarga el frida-server de esa versión y ABI desde las releases oficiales:
VER=17.31.1; ABI=arm64            # ABI: arm64 | arm | x86_64 | x86
curl -L -o /tmp/frida-server.xz \
  https://github.com/frida/frida/releases/download/$VER/frida-server-$VER-android-$ABI.xz
unxz -f /tmp/frida-server.xz      # deja /tmp/frida-server  (si no tienes unxz: brew install xz)
# 3. Cópialo al equipo y dale permisos:
adb push /tmp/frida-server /data/local/tmp/frida-server
adb shell 'su -c "chmod 755 /data/local/tmp/frida-server"'
adb shell '/data/local/tmp/frida-server --version'        # debe imprimir $VER
```

**b) `tracer`** (bloque A4) — trazador `ptrace` mínimo, se compila de `tools/lab/ptrace_tracer.c` con el clang del NDK, para la ABI del equipo:

```sh
NDK=$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/darwin-x86_64/bin
$NDK/aarch64-linux-android24-clang tools/lab/ptrace_tracer.c -o /tmp/tracer   # arm64
# ARMv7:  $NDK/armv7a-linux-androideabi24-clang tools/lab/ptrace_tracer.c -o /tmp/tracer
adb push /tmp/tracer /data/local/tmp/tracer
adb shell 'su -c "chmod 755 /data/local/tmp/tracer"'
```

**c) frida parchado** (bloque E1, *opcional*) — un `frida-server` cuyo **nombre de proceso, símbolos y cadenas detectables** se han renombrado para evadir la detección **por nombre de módulo**; sirve para comprobar que A6/A7 lo cazan igual por **memoria**. No es un binario oficial. Si ya está en `/data/local/tmp/hluda-server`, úsalo. Si no, hay dos formas de obtenerlo, **ambas detalladas paso a paso en el [Anexo A](#anexo-a--cómo-obtener-un-frida-server-parchado)**:

- **Método 1 — Frida-Patcher (recomendado):** parchea el binario **oficial** de cualquier versión (rápido, no recompila). Es el fiable: igualas la versión de tu cliente y no dependes de un prebuild.
- **Método 2 — strongR-frida / *hluda*:** un frida recompilado con parches anti-detección; es el binario (`hluda-server` 16.1.11) que se usó el 30/12. **Aviso:** los releases *recientes* de esos repos son solo código fuente, pero los **tags antiguos sí traen el binario** en *Assets* (el 16.1.11 del equipo se descargó de ahí; verificado por hash). Ver Anexo A.

El **cliente del host debe ser de la misma versión mayor.menor** que el binario parchado (§2.4): si parcheaste una 17.x, usa el `python3` normal; si usas el prebuild 16.x, usa `~/adjoe-lab/venv-frida16`. E1 es la **única** prueba que depende de un binario no oficial; si la omites, A6/A7 quedan cubiertos por `frida-server` estándar (§5.3).

### 2.4 Cliente Frida en el host

El host necesita el módulo `frida` de Python en la **misma versión** que el `frida-server` del equipo. Para E1 (hluda 16.x) conviene un entorno virtual aparte con esa versión, porque cliente y servidor deben coincidir:

```sh
pip3 install 'frida==17.31.1'                 # para frida-server 17.x  (ajusta a tu versión)
# venv separado para hluda 16.x (solo si vas a hacer E1):
python3 -m venv ~/adjoe-lab/venv-frida16
~/adjoe-lab/venv-frida16/bin/pip install 'frida==16.1.11'
```

`~/adjoe-lab/` es la carpeta de trabajo del laboratorio en el host (ver [06](06-guia-laboratorio.md)); ahí residen también `openssl-android-*`, los `evidence/build-NNN/` con las referencias, el venv de Frida 16 y `tls-defines.json` (CA y pines de laboratorio en base64). Si no la tienes, créala: `mkdir -p ~/adjoe-lab/testkit`.

### 2.5 Selección del dispositivo

Con un solo equipo conectado basta; si hay varios (p. ej. emuladores), fija el serial para que todas las órdenes `adb` lo apunten. Compruébalo con `adb devices`.

```sh
export ANDROID_SERIAL=XXXXXXXXXXXX     # el serial que muestra: adb devices
```

---

## 3. Arnés de prueba

Los checks se invocan **desde dentro de la app** vía la API del SDK. Para automatizar A y B hace falta ejecutarlos en bucle mientras se inyecta/altera en caliente. Dos caminos:

- **Camino 1 (recomendado para validar la librería):** una mini-app consumidora con un modo *watch* que llama al SDK en bucle y escribe a `logcat`. Es la que se usó el 30/12. Reutiliza tu `applicationId` y tu firma reales si quieres probar también A1.
- **Camino 2:** tu app real, si ya expone un punto donde repetir `collectSignals()`/`verifyIntegrity()` (p. ej. una pantalla de diagnóstico). Sustituye los `am start ... --es mode watch` por la acción que dispare esos llamados.

Los tres archivos de este arnés **los creas tú** en `~/adjoe-lab/testkit/` del host (no vienen en el repositorio). Los comandos de abajo los escriben ahí con `cat`. Ajusta en ellos tres marcadores: `io.tu.paquete` (tu `applicationId`), `t.Main` (tu actividad) y `<sha256-firmante-en-hex>` (§3.1).

```sh
mkdir -p ~/adjoe-lab/testkit && cd ~/adjoe-lab/testkit
```

### 3.1 Actividad *watch* (Camino 1, Java)

Es una actividad del APK de prueba, no un archivo suelto: va dentro de un proyecto Android mínimo que depende solo del AAR `security-android` (ver el consumidor nativo de ejemplo en [10 §7](10-guia-build-e-integracion.md)). Llama a `initialize(expectedPackage, expectedSigners)` con tu paquete y la huella SHA-256 de tu firmante (para A1 `CLEAR`), y repite señales+integridad. Guarda este archivo como `app/src/main/java/t/Main.java` de ese proyecto:

```java
// t/Main.java — consumidor mínimo; depende solo del AAR security-android
package t;
import android.app.Activity; import android.os.Bundle; import android.util.Log;
import io.adjoe.protections.SecuritySdk; import java.util.*;
public class Main extends Activity {
  static final String CA = "-----BEGIN CERTIFICATE-----\n...tu CA de laboratorio...\n-----END CERTIFICATE-----\n";
  @Override public void onCreate(Bundle b) {
    super.onCreate(b);
    new Thread(() -> {
      SecuritySdk s = new SecuritySdk(this);
      try {
        String mode = getIntent().getStringExtra("mode"); if (mode == null) mode = "all";
        // Para A1 CLEAR: paquete y huella SHA-256 reales del firmante del APK.
        s.initialize("io.tu.paquete", Arrays.asList("<sha256-firmante-en-hex>"));
        if (mode.equals("watch")) {
          int rounds = getIntent().getIntExtra("rounds", 40);
          for (int r = 0; r < rounds; r++) {
            StringBuilder sb = new StringBuilder("w" + r + " ");
            for (Object c : (List<?>) s.collectSignals().get("checks")) {
              Map<?,?> m = (Map<?,?>) c; String id = "" + m.get("checkId");
              if (id.equals("ROOT_SU_PATH") || id.equals("TRACER_PID") || id.equals("FRIDA_MODULE_MARKERS")
                  || id.equals("WRITABLE_EXEC_MAPPINGS") || id.equals("PRIVATE_EXEC_MEMFD"))
                sb.append(id).append("=").append(m.get("status")).append(" ");
            }
            Map<?,?> ig = s.verifyIntegrity(); sb.append("INTEG=").append(ig.get("status"));
            if (!"MATCH".equals(ig.get("status")))
              for (Object c : (List<?>) ig.get("checks")) { Map<?,?> m = (Map<?,?>) c;
                if (!"MATCH".equals(m.get("status"))) sb.append(" ").append(m.get("checkId")).append(":").append(m.get("status")); }
            Log.i("ADJOET", sb.toString());
            try { Thread.sleep(1500); } catch (Exception e) {}
          }
        } else { // "all": una pasada A+B+C+D
          for (Object c : (List<?>) s.collectSignals().get("checks")) { Map<?,?> m = (Map<?,?>) c;
            Log.i("ADJOET", "sig " + m.get("checkId") + "=" + m.get("status") + "/" + m.get("reasonCode")); }
          Log.i("ADJOET", "integrity " + s.verifyIntegrity());
          Log.i("ADJOET", "tls-good " + s.verifyNativeTls("<host>", 443, CA,
              Arrays.asList("sha256/<pin-bueno>", "sha256/<pin-respaldo>"), null).get("reasonCode"));
          Log.i("ADJOET", "tls-wrongpin " + s.verifyNativeTls("<host>", 443, CA,
              Arrays.asList("sha256/AAAA...AAA=", "sha256/<pin-respaldo>"), null).get("reasonCode"));
          Log.i("ADJOET", "gate " + s.enforceStartupPinning("PAYMENTS_API"));
        }
      } catch (Throwable t) { Log.e("ADJOET", "FAIL", t); }
      Log.i("ADJOET", "end " + System.currentTimeMillis());
    }).start();
  }
}
```

La huella del firmante del APK (el `<sha256-firmante-en-hex>` de arriba) se obtiene con:

```sh
$ANDROID_HOME/build-tools/34.0.0/apksigner verify --print-certs tu-app.apk | grep -i 'SHA-256'
# copia los 64 hex del "Signer #1 certificate SHA-256 digest", sin los dos puntos
```

### 3.2 Scripts del host

Créalos en `~/adjoe-lab/testkit/`. El primero lanza la app y lee `logcat`; el segundo adjunta Frida.

**`~/adjoe-lab/testkit/dev-run.sh`** — lanza un modo y recoge `logcat` hasta el centinela `end`:

```sh
cat > ~/adjoe-lab/testkit/dev-run.sh <<'SH'
#!/bin/sh
# dev-run.sh <mode> [filtro-grep]
PKG=io.tu.paquete; ACT=$PKG/t.Main         # ajusta a tu componente
mode=${1:-all}; filt=${2:-ADJOET}
adb shell input keyevent KEYCODE_WAKEUP >/dev/null 2>&1; adb shell wm dismiss-keyguard >/dev/null 2>&1
adb logcat -c; adb shell am force-stop $PKG
adb shell am start -n $ACT --es mode "$mode" >/dev/null 2>&1
for i in $(seq 30); do adb logcat -d | grep -q 'ADJOET.* end ' && break; sleep 1; done
adb logcat -d | grep -E "$filt" | sed 's/.*ADJOET *: //'
SH
chmod +x ~/adjoe-lab/testkit/dev-run.sh
```

**`~/adjoe-lab/testkit/hold.py`** — adjunta Frida a la app por PID y mantiene la sesión N segundos:

```sh
cat > ~/adjoe-lab/testkit/hold.py <<'PY'
# hold.py <paquete> <segundos> [host:puerto]   (sin 3er arg => modo USB, puerto por defecto)
import frida, sys, time, subprocess
pid = int(subprocess.check_output(['adb','shell','pidof',sys.argv[1]]).split()[0])
if len(sys.argv) > 3:                       # servidor en puerto no estándar (fridapatch -p)
    port = sys.argv[3].split(':')[1]
    subprocess.run(['adb','forward','tcp:'+port,'tcp:'+port])
    d = frida.get_device_manager().add_remote_device(sys.argv[3])
else:
    d = frida.get_usb_device(timeout=10)
s = d.attach(pid); sc = s.create_script("send('attached '+Process.id)")
sc.on('message', lambda m,_: print(m.get('payload'), flush=True)); sc.load()
print('HOLD pid=%d %ds' % (pid, int(sys.argv[2])), flush=True)
time.sleep(int(sys.argv[2])); sc.unload(); s.detach(); print('RELEASED', flush=True)
PY
```

Ejecuta `dev-run.sh` con `sh ~/adjoe-lab/testkit/dev-run.sh ...` y `hold.py` con `python3 ~/adjoe-lab/testkit/hold.py ...` (o con `~/adjoe-lab/venv-frida16/bin/python` para un hluda 16.x en E1). Si el servidor parchado corre en puerto no estándar, añade el endpoint: `python3 hold.py io.tu.paquete 15 127.0.0.1:41337`. Las órdenes de las secciones 5–8 asumen que estás en `~/adjoe-lab/testkit/`:

```sh
cd ~/adjoe-lab/testkit
```

> En Android *jailed* Frida solo adjunta si `frida-server` corre **como root**. Arráncalo en una terminal que mantenga la sesión `su` abierta (ver §4), no con `nohup ... &` desde `adb`, o verás `need Gadget to attach`.

---

## 4. Preparación del dispositivo

**Paso 1 — arrancar `frida-server` como root y dejarlo vivo.** Debe quedar en primer plano en **su propia ventana de terminal**; no lo mandes al fondo con `&` desde `adb` (al cerrarse la sesión `su` el proceso muere y Frida reporta *jailed*). Abre una terminal nueva solo para esto y no la cierres mientras pruebas:

```sh
# Terminal 1 (déjala abierta todo el rato):
export ANDROID_SERIAL=XXXXXXXXXXXX
adb shell 'su -c /data/local/tmp/frida-server'
```

**Paso 2 — comprobar desde el host** (en otra terminal) que cliente y servidor se entienden; debe listar procesos sin error:

```sh
python3 -c "import frida; print(len(frida.get_usb_device(timeout=8).enumerate_processes()), 'procesos')"
```

Si falla con *unable to locate Android dynamic linker* o *need Gadget*, el `frida-server` no está corriendo como root: revisa la Terminal 1. Si falla por versión, cliente (§2.4) y servidor (§2.3) no coinciden.

**Paso 3 — instalar el APK bajo prueba y confirmar que sus `.so` son las del build** (si difieren, las referencias de integridad no aplican). Ajusta las rutas al AAR y al APK de tu build:

```sh
AAR=~/adjoe-lab/evidence/build-NNN/security-android.aar      # el de tu build
APK=~/ruta/a/tu-app.apk
adb install -r "$APK"
for a in arm64-v8a armeabi-v7a; do for l in protection integrity; do
  echo "$a/$l AAR=$(unzip -p "$AAR" jni/$a/libadjoe_$l.so | shasum -a256 | cut -c1-16) \
APK=$(unzip -p "$APK" lib/$a/libadjoe_$l.so | shasum -a256 | cut -c1-16)"; done; done
# cada par AAR=/APK= debe coincidir
```

Para E1 (hluda) se cambia de servidor: se detiene `frida-server` y se arranca `hluda-server` en la Terminal 1 (ver §5.4). Solo uno de los dos puede estar activo a la vez (ambos usan el mismo puerto).

---

## 5. Bloque A — señales

### 5.1 Línea base (una pasada)

```sh
sh dev-run.sh all 'sig '
```

Esperado en equipo físico limpio: `ROOT_SU_PATH=DETECTED` (si hay root), el resto `CLEAR`, `PACKAGE_IDENTITY=CLEAR` si configuraste paquete+firma.

### 5.2 A4 — trazador ptrace real

```sh
adb shell am force-stop io.tu.paquete; adb logcat -c
adb shell am start -n io.tu.paquete/t.Main --es mode watch --ei rounds 24 >/dev/null; sleep 4
PID=$(adb shell pidof io.tu.paquete | tr -d '\r')
adb shell "su -c '/data/local/tmp/tracer $PID 12'" &      # adjunta 12 s
for i in $(seq 25); do adb logcat -d | grep -q 'ADJOET.* end ' && break; sleep 1; done
adb logcat -d | grep ADJOET | sed 's/.*ADJOET *: //' | grep '^w' | grep -o 'TRACER_PID=[A-Z]*'
```

Esperado: `CLEAR` → `DETECTED` durante la ventana → `CLEAR`.

### 5.3 A5/A6/A7 — Frida estándar (attach en caliente)

Con `frida-server` corriendo (§4):

```sh
adb shell am force-stop io.tu.paquete; adb logcat -c
adb shell am start -n io.tu.paquete/t.Main --es mode watch --ei rounds 30 >/dev/null; sleep 6
python3 hold.py io.tu.paquete 18
for i in $(seq 30); do adb logcat -d | grep -q 'ADJOET.* end ' && break; sleep 1; done
adb logcat -d | grep ADJOET | sed 's/.*ADJOET *: //' | grep '^w'
```

Esperado: rondas limpias `CLEAR`; durante el *attach* `FRIDA_MODULE_MARKERS`, `WRITABLE_EXEC_MAPPINGS` y `PRIVATE_EXEC_MEMFD` → `DETECTED`; tras `RELEASED`, `CLEAR`.

### 5.4 E1 — Frida parchado (*hluda* / Frida-Patcher)

Usa el binario parchado de §2.3c (da igual que lo hayas producido con Frida-Patcher o sea un prebuild *hluda*). Detén `frida-server`, arranca el parchado en la Terminal 1 y adjunta con el cliente de la **misma versión**:

```sh
adb shell 'su -c "pkill -9 -f frida-server"'
adb shell 'su -c /data/local/tmp/hluda-server'            # Terminal 1, déjala abierta
# ... lanzar watch como en 5.3 ...
# binario parchado 17.x (fridapatch, puerto por defecto):
python3 hold.py io.tu.paquete 15
# prebuild hluda 16.x:
# ~/adjoe-lab/venv-frida16/bin/python hold.py io.tu.paquete 15
# si lo parcheaste con puerto no estándar (-p 41337): añade el endpoint
# python3 hold.py io.tu.paquete 15 127.0.0.1:41337
```

Esperado: `FRIDA_MODULE_MARKERS` se mantiene `CLEAR` (evadido por el renombrado), pero `WRITABLE_EXEC_MAPPINGS` (y según el modo `PRIVATE_EXEC_MEMFD`) → `DETECTED`, porque el motor de instrumentación sigue mapeando páginas ejecutables en memoria, algo que el parcheo del nombre no cambia. Esa es la cobertura de la evasión E1.

> La corrida registrada en [07](07-evidencias.md) usó el prebuild `hluda-server` 16.1.11. Un binario de Frida-Patcher (p. ej. 17.x renombrado) se comporta igual en E1: evade el nombre, cae por memoria. Lo que cambia es solo cómo conecta el cliente (versión y, si tocaste el puerto, endpoint).

### 5.5 A1 — re-firma

Vuelve a firmar el APK con otra clave e instálalo; `PACKAGE_IDENTITY` → `DETECTED/IDENTITY_DIFFERENT`. (Se puede hacer en emulador.)

```sh
keytool -genkeypair -keystore /tmp/otra.ks -storepass android -keypass android -alias t -keyalg RSA -keysize 2048 -dname CN=t
cp tu-app.apk /tmp/resigned.apk
$ANDROID_HOME/build-tools/34.0.0/apksigner sign --ks /tmp/otra.ks --ks-pass pass:android /tmp/resigned.apk
adb install -r /tmp/resigned.apk && sh dev-run.sh signals 'PACKAGE_IDENTITY'
```

---

## 6. Bloque B — integridad (alteración y restauración)

Usa `tools/lab/adjoe_integrity_device_tamper.py` (necesita `frida-server` y SELinux permisivo para restaurar páginas de código). El script lee la dirección de los headers `f06/f07/f08_reference.h` del build, altera un byte/slot vía `/proc/<pid>/mem` como root, ejecuta `--run` mientras está alterado y restaura al terminar.

> El script trae el paquete `com.example.adjoe_protections_example`. Si tu APK usa otro, cópialo y sustituye la constante `PACKAGE`, o prueba con el APK de ejemplo.

```sh
adb shell 'su -c "setenforce 0"'                          # permisivo solo para el tamper
REF=~/adjoe-lab/evidence/build-00X/references/generated/release
run_tamper() {  # <function|segment|got>
  adb shell am force-stop io.tu.paquete; adb logcat -c
  adb shell am start -n io.tu.paquete/t.Main --es mode watch --ei rounds 16 >/dev/null; sleep 4
  python3 tools/lab/adjoe_integrity_device_tamper.py "$1" --device $ANDROID_SERIAL \
    --reference-dir $REF --run "sleep 9"
  for i in $(seq 22); do adb logcat -d | grep -q 'ADJOET.* end ' && break; sleep 1; done
  adb logcat -d | grep ADJOET | sed 's/.*ADJOET *: //' | grep '^w' | grep 'MISMATCH'
}
run_tamper function     # → INTEG=MISMATCH FUNCTION_CODE
run_tamper segment      # → INTEG=MISMATCH EXECUTABLE_SEGMENTS
run_tamper got          # → INTEG=MISMATCH GOT_REFERENCES
adb shell 'su -c "setenforce 1"'                          # restaurar enforcing
```

Esperado en cada modo: rondas antes/después del `--run` con `INTEG=MATCH`, y durante la ventana `MISMATCH` en el check correspondiente. El script imprime `altered` y `restored` con el byte/puntero antes y después.

> ARMv7: pasa `--reference-dir .../references-armv7/generated/release` e instala el APK en un equipo o split ARMv7.

---

## 7. Bloque C — TLS con pinning

Con el modo `all` (§5.1) se registran `tls-good` y `tls-wrongpin`. Para la CA distinta, repite con el PEM de otra CA:

| Caso | Pines / CA | Esperado (`reasonCode`) |
|---|---|---|
| Pin válido | pin real + respaldo, CA correcta | `PIN_MATCH` |
| Pin distinto | pin inexistente + respaldo, CA correcta | `PIN_MISMATCH` |
| CA distinta | pin real, **otra** CA | `TLS_OR_CERTIFICATE_ERROR` |
| CA compilada | `verifyEmbeddedNativeTls(host, 443, pins)` | `PIN_MATCH` si el host está en la política embebida |

> Si el DNS del equipo falla hacia el host de laboratorio, pasa `connectIp` a `verifyNativeTls`. Con VPN activa (p. ej. WireGuard) el TLS nativo puede dar `NETWORK_ERROR`: detén la VPN durante C y D.

---

## 8. Bloque D — gate de arranque

```sh
# D1 — online, política OK
sh dev-run.sh gate 'gate '          # → status=ALLOWED, action=CONTINUE

# D3 — sin red con build NOTIFY_APP
adb shell svc wifi disable; adb shell svc data disable; sleep 4
sh dev-run.sh gate 'gate '          # → BLOCKED, reasonCode=NETWORK_ERROR, action=NOTIFY_APP
adb shell svc wifi enable; adb shell svc data enable

# D2 — fallo de pin/CA/política (build CLOSE_APP, o política no sembrada / pin errado)
sh dev-run.sh gate 'gate '          # → BLOCKED, action=CLOSE_ACTIVITY
```

- D1 exige que la clave embebida corresponda a la política servida (§2.1) y red hacia el endpoint.
- D3 exige build con `NOTIFY_APP`; con `CLOSE_APP` ese mismo caso da `action=CLOSE_ACTIVITY`.
- En app **nativa** el SDK no cierra la app: la app debe actuar según `action`. En el plugin Flutter el gate llama `finishAffinity()` salvo `CONTINUE`/`NOTIFY_APP`.

---

## 9. Resultados esperados (resumen)

| Prueba | Estado limpio | Bajo ataque | Tras limpiar |
|---|---|---|---|
| A4 TRACER_PID | `CLEAR` | `DETECTED` (ptrace) | `CLEAR` |
| A5 FRIDA_MODULE_MARKERS | `CLEAR` | `DETECTED` (frida-server); `CLEAR` con frida parchado | `CLEAR` |
| A6 WRITABLE_EXEC_MAPPINGS | `CLEAR` | `DETECTED` (frida-server y frida parchado) | `CLEAR` |
| A7 PRIVATE_EXEC_MEMFD | `CLEAR` | `DETECTED` (frida-server) | `CLEAR` |
| B1/B2/B3 | `MATCH` | `MISMATCH` en el check alterado | `MATCH` |
| C pin válido / distinto / CA | `PIN_MATCH` | `PIN_MISMATCH` / `TLS_OR_CERTIFICATE_ERROR` | — |
| D1 / D3 | `ALLOWED` | — | `NETWORK_ERROR`+`NOTIFY_APP` sin red |

Compara con [07](07-evidencias.md): si tu build no muestra lo mismo, revisa que referencias, política y APK sean del mismo build y que las versiones Frida cliente/servidor coincidan.

---

## 10. Limitaciones conocidas (no son fallos del APK)

- **E2 (Magisk DenyList):** con la DenyList aplicada a la app, `ROOT_SU_PATH` pasa a `CLEAR` (oculta las rutas `su`). La señal es contexto, no prueba de ausencia de root. Ver SW-208.
- **E5 (falseo local):** con root + Frida se puede forzar `verifyIntegrity()` a `MATCH` interceptando la comparación nativa. Confirma que los resultados locales no son atestación: el backend necesita su propio desafío. Ver SW-501.
- **A4 vs Frida:** `TRACER_PID` cubre `ptrace` real, no la inyección de Frida (que no deja trazador). Es esperado; para Frida valen A5–A7.

---

## 11. Restauración del dispositivo

Al terminar, deja el equipo como estaba:

```sh
adb shell 'su -c "pkill -9 -f frida-server; pkill -9 -f hluda-server; setenforce 1; getenforce"'
adb shell svc wifi enable; adb shell svc data enable
# Si aplicaste DenyList en E2, revierte el estado previo de la DenyList.
adb uninstall io.tu.paquete            # si instalaste un consumidor de prueba
adb shell 'su -c "rm -f /data/local/tmp/tracer"'   # opcional
```

Verifica: `getenforce` = `Enforcing`, sin `frida-server`/`hluda-server`, red activa.

---

## 12. Checklist

| # | Paso | Hecho |
|---|---|---|
| 1 | APK y referencias/`embedded_policy.h` del **mismo** build | |
| 2 | `.so` del APK = `.so` del AAR (SHA-256) | |
| 3 | Clave embebida corresponde a la política servida (para D1) | |
| 4 | Versión de `frida-server` = cliente Frida del host | |
| 5 | A: base limpia, A4 ptrace, A5–A7 Frida, E1 hluda, A1 re-firma | |
| 6 | B: F06/F07/F08 `MISMATCH` y restauración a `MATCH` | |
| 7 | C: pin válido / distinto / CA distinta | |
| 8 | D: `CONTINUE`, `CLOSE_ACTIVITY`, `NOTIFY_APP` | |
| 9 | Resultados comparados con [07](07-evidencias.md) | |
| 10 | Dispositivo restaurado (enforcing, sin Frida, red activa, DenyList intacta) | |

---

## Anexo A — Cómo obtener un frida-server parchado

El bloque **E1** (§5.4) necesita un `frida-server` cuyo nombre de proceso, hilos y cadenas internas estén **renombrados**, para comprobar que la librería lo sigue detectando por **memoria** (`WRITABLE_EXEC_MAPPINGS`, `PRIVATE_EXEC_MEMFD`) aunque evada la detección por **nombre de módulo** (`FRIDA_MODULE_MARKERS`). Aquí están los dos métodos, completos. Elige **uno**; para E1 cualquiera sirve.

| | Método 1 — Frida-Patcher | Método 2 — strongR-frida / *hluda* |
|---|---|---|
| Qué hace | Reescribe el binario **oficial** ya compilado (renombra proceso/firmas; opcional puerto) | Recompila Frida desde el *upstream* aplicando parches anti-detección |
| Versión | **Cualquiera** (parcheas el `.xz` oficial de la versión que quieras) | La que exista como prebuild, o la que compiles tú |
| Esfuerzo | Minutos, solo `python3` | Prebuild = minutos; compilar = build en CI (lento) |
| Es lo que usaste | Sí, en tus notas previas (`sysmon`) | Sí, el binario del 30/12 (`hluda-server` 16.1.11) |

En ambos métodos, la **versión del binario debe coincidir** (mayor.menor) con el cliente Frida del host (§2.4).

### A.1 Método 1 — Frida-Patcher (parcheo del binario oficial)

Parchea el `frida-server` oficial sin recompilarlo: le cambia el nombre de proceso, las firmas internas y, si se lo pides, el puerto. Como parte del `.xz` oficial, puedes elegir **exactamente** la versión de tu cliente.

**Paso 1 — clonar la herramienta.**

```sh
git clone https://github.com/TK757567/Frida-Patcher.git ~/adjoe-lab/Frida-Patcher
cd ~/adjoe-lab/Frida-Patcher
python3 fridapatch.py -h        # fuente autoritativa de las opciones de TU copia
```

**Paso 2 — descargar el `frida-server` oficial de la versión/ABI de tu cliente** (igual que §2.3a). Si el repo ya trae un `.xz` de la versión que quieres, puedes usar ese; si no, descárgalo:

```sh
VER=17.31.1; ABI=arm64            # VER = versión de tu cliente (§2.4); ABI: arm64|arm|x86_64|x86
curl -L -o frida-server-$VER-android-$ABI.xz \
  https://github.com/frida/frida/releases/download/$VER/frida-server-$VER-android-$ABI.xz
```

**Paso 3 — parchear.** Para E1 lo más simple es **conservar el puerto por defecto** (27042), así el cliente lo ve por USB y `hold.py` funciona sin tocar nada:

```sh
# salida llamada hluda-server, renombrado de proceso + firmas, puerto por defecto:
python3 fridapatch.py frida-server-$VER-android-$ABI.xz -o hluda-server -s 1337 --patch-signatures
```

Flags (según la salida de `fridapatch.py` registrada en tus notas):

| Flag | Efecto |
|---|---|
| `-o <nombre>` | nombre del binario de salida (y del proceso que aparece en memoria) |
| `-s <n>` | semilla para la aleatorización de las cadenas renombradas |
| `-p <puerto>` | puerto de escucha a compilar (p. ej. `41337`); requiere `--patch-port` |
| `--patch-port` | aplica el cambio de puerto |
| `--patch-signatures` | renombra las firmas/strings detectables (`frida`, `gum`, rpc, hilos…) |

**Paso 4 — desplegar y verificar.**

```sh
adb push hluda-server /data/local/tmp/hluda-server
adb shell 'su -c "chmod 755 /data/local/tmp/hluda-server"'
adb shell '/data/local/tmp/hluda-server --version'      # debe imprimir $VER
```

> **Variante con puerto no estándar** (como el `sysmon` de tus notas, `-p 41337 --patch-port`). El servidor **deja de verse por USB**: arráncalo con `-D`, redirige el puerto y conecta el cliente por `-H`:
> ```sh
> adb shell 'su -c "/data/local/tmp/hluda-server -D"'   # Terminal 1
> adb forward tcp:41337 tcp:41337
> frida-ps -H 127.0.0.1:41337                            # comprobar
> python3 ~/adjoe-lab/testkit/hold.py io.tu.paquete 15 127.0.0.1:41337   # E1 con endpoint
> ```
> Para E1 **no hace falta** cambiar el puerto; la evasión que se prueba es por nombre, no por puerto.

### A.2 Método 2 — strongR-frida / *hluda* (frida anti-detección recompilado)

Es un Frida **recompilado** desde el *upstream* aplicando un juego de parches anti-detección (renombran `frida-server`, el RPC `re.frida.server`, el hilo `gum-js-loop`, `gmain`, el símbolo `frida_agent_main`, etc.; la lista está en el README del repo). El binario `hluda-server` 16.1.11 del equipo del 30/12 pertenece a esta familia. El nombre de los binarios publicados es, literalmente, `hluda-server-...`.

**Fuentes (elige una):**

| Repo | Asset del servidor | Nota (verificado 30/12/2026) |
|---|---|---|
| `hzzheyang/strongR-frida-android` | `hluda-server-<VER>-android-<ABI>.xz` | **tags antiguos traen binario** (p. ej. 16.1.11, 822 descargas); los *recientes* solo "Source code" |
| `Ylarod/Florida` | `florida-server-<VER>-android-<ABI>.gz` | **mantenido**, mismo patrón por tag; el 16.1.11 también publica binario |
| `AAAA-Project/Patchs` | — (solo los `.patch`) | se usan al compilar (A.2.2) |

**A.2.1 — Descargar un prebuild (si el *tag* de tu versión lo trae).**

> ⚠️ **No todos los releases traen binario, pero muchos sí.** Los releases *recientes* de `hzzheyang/strongR-frida-android` y `Ylarod/Florida` muestran solo "Source code (zip/tar.gz)" — por eso, si abres el *latest* o bajas el "Source code" (como tu `strongR-frida-android-17.32.3`, que solo trae README + `img/` + `build.yml`), no ves binario. **Pero los tags antiguos sí adjuntan el binario en la sección *Assets*.** Verificado: el `hluda-server` 16.1.11 del equipo es **byte a byte** (sha256 `a59b13bb…`) el asset `hluda-server-16.1.11-android-arm64.xz` de strongR (tag 16.1.11). Abre el **tag concreto** de tu versión y despliega *Assets*; si ese tag no trae binario, usa el **Método 1** o compila (A.2.2).

```sh
# Ejemplo VERIFICADO (strongR, arm64, 16.1.11). OJO a la extensión real del asset:
#   strongR:  hluda-server-<VER>-android-<ABI>.xz   ->  unxz
#   Florida:  florida-server-<VER>-android-<ABI>.gz ->  gunzip
VER=16.1.11; ABI=arm64            # ABI: arm | arm64 | x86 | x86_64
curl -L -o /tmp/hluda.xz \
  https://github.com/hzzheyang/strongR-frida-android/releases/download/$VER/hluda-server-$VER-android-$ABI.xz
unxz -f /tmp/hluda.xz                                     # deja /tmp/hluda (el ELF)
adb push /tmp/hluda /data/local/tmp/hluda-server
adb shell 'su -c "chmod 755 /data/local/tmp/hluda-server"'
adb shell '/data/local/tmp/hluda-server --version'       # iguala el cliente: pip install 'frida==16.1.11'
```

> El cliente del host debe ser de esa **misma** versión (16.1.11 → usa `~/adjoe-lab/venv-frida16`). Si no hay prebuild del tag que necesitas, el **Método 1 (Frida-Patcher)** parchea la versión exacta que quieras y da el mismo resultado en E1 (verificado 30/12, ver [07](07-evidencias.md) fila E1b).

**A.2.2 — Compilar tú mismo (cuando no hay prebuild de tu versión).** El workflow del repo (`.github/workflows/build.yml`, que ya tienes en tu descarga) es la receta autoritativa: corre en **Linux (ubuntu-22.04)** con NDK **r25b**. No es práctico en macOS; hazlo en una VM/host Linux o dejando que lo haga GitHub Actions. Los pasos reales que ejecuta el workflow, para reproducirlo a mano en Linux:

```sh
# deps (Ubuntu): build-essential ninja-build gcc-multilib g++-multilib flex bison ruby ruby-dev
#                python3-dev python3-pip libc6-dev-i386 ; gem install fpm ; pip install lief
export ANDROID_NDK_ROOT=/ruta/al/android-ndk-r25b
git clone https://github.com/AAAA-Project/Patchs
git clone --recurse-submodules https://github.com/frida/frida
cd frida
# (opcional) fija la versión a tu cliente; los parches siguen al latest, una versión vieja puede no aplicar:
#   git checkout <VER> && git submodule update --init --recursive
for path in ../Patchs/strongR-frida/*; do
  name=$(basename "$path")
  ( cd subprojects/$name && git am ../../../Patchs/strongR-frida/$name/*.patch )
done
cd ..
mkdir build-android-arm64 && cd build-android-arm64
../frida/configure --host=android-arm64     # arm | arm64 | x86 | x86_64
make
# binario resultante:
#   build-android-arm64/subprojects/frida-core/server/frida-server  -> renómbralo hluda-server y despliega como en A.2.1
```

> Dos avisos honestos: (1) el conjunto de parches sigue al **último** Frida, así que compilar una versión antigua puede fallar al aplicar `git am`; usa la versión que casa con los parches o el Método 1. (2) Alternativa sin montar todo: hacer un *fork* y dejar que **GitHub Actions** compile — pero el `build.yml` depende de *secrets* propios del autor (`GIT_OWNER`, `GIT_REPO`, `PATCH_REPO`, `GIT_CREDENTIALS`), así que tendrías que adaptarlo. Para E1, el **Método 1 es más simple** y da el mismo resultado (evade nombre, cae por memoria) en cualquier versión y en minutos.

### A.3 Conectar el cliente a un binario parchado

| Caso | Arranque del servidor (Terminal 1) | Conexión del cliente |
|---|---|---|
| Puerto por defecto (recomendado E1) | `adb shell 'su -c /data/local/tmp/hluda-server'` | USB: `frida.get_usb_device()` / `python3 hold.py <pkg> <seg>` |
| Puerto no estándar (`-p 41337`) | `adb shell 'su -c "/data/local/tmp/hluda-server -D"'` + `adb forward tcp:41337 tcp:41337` | `-H 127.0.0.1:41337` / `python3 hold.py <pkg> <seg> 127.0.0.1:41337` |
| Prebuild 16.x | igual (puerto por defecto) | venv: `~/adjoe-lab/venv-frida16/bin/python hold.py <pkg> <seg>` |

Solo puede haber **un** servidor activo a la vez en un mismo puerto: detén `frida-server` antes de arrancar el parchado (`adb shell 'su -c "pkill -9 -f frida-server"'`). Con esto, ve a §5.4 para ejecutar E1.
