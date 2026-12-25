package dev.runtimeintegritylab.runtime_integrity_lab

import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.io.File
import java.security.MessageDigest
import java.util.zip.ZipFile
import java.util.concurrent.Executors

class MainActivity : FlutterActivity() {
    private external fun loadedTargetPath(): String?
    private external fun expectedTargetDigest(): String?
    private val identityWorker = Executors.newSingleThreadExecutor()

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "runtime_integrity/identity")
            .setMethodCallHandler { call, result ->
                if (call.method != "check") {
                    result.notImplemented()
                } else {
                    identityWorker.execute {
                        val status = checkInstalledTarget()
                        runOnUiThread { result.success(status) }
                    }
                }
            }
    }

    private fun checkInstalledTarget(): String {
        return try {
            val path = loadedTargetPath() ?: return "INDETERMINADO"
            val expected = expectedTargetDigest() ?: return "INDETERMINADO"
            if (!expected.matches(Regex("[0-9a-f]{64}"))) return "INDETERMINADO"
            val digest = MessageDigest.getInstance("SHA-256")
            val parts = path.split("!/", limit = 2)
            val stream = if (parts.size == 2) {
                val apk = File(parts[0]).canonicalFile
                val installed = (listOfNotNull(applicationInfo.sourceDir) +
                    (applicationInfo.splitSourceDirs?.toList() ?: emptyList()))
                    .map { File(it).canonicalFile }
                if (apk !in installed || parts[1] != "lib/arm64-v8a/libtarget.so") return "INDETERMINADO"
                val zip = ZipFile(apk)
                zip.use { archive ->
                    val entries = archive.entries().asSequence().filter { it.name == parts[1] }.toList()
                    if (entries.size != 1 || entries[0].isDirectory || entries[0].size !in 1..16777216) return "INDETERMINADO"
                    archive.getInputStream(entries[0]).use { input ->
                        val buffer = ByteArray(8192)
                        var total = 0L
                        while (true) {
                            val count = input.read(buffer)
                            if (count < 0) break
                            total += count
                            if (total > 16777216) return "INDETERMINADO"
                            digest.update(buffer, 0, count)
                        }
                        if (total != entries[0].size) return "INDETERMINADO"
                    }
                }
                null
            } else {
                val file = File(path).canonicalFile
                val nativeDir = File(applicationInfo.nativeLibraryDir).canonicalFile
                if (file.parentFile != nativeDir || file.name != "libtarget.so" ||
                    !file.isFile || file.length() !in 1..16777216) return "INDETERMINADO"
                file.inputStream()
            }
            stream?.use { input ->
                val buffer = ByteArray(8192)
                var total = 0L
                while (true) {
                    val count = input.read(buffer)
                    if (count < 0) break
                    total += count
                    if (total > 16777216) return "INDETERMINADO"
                    digest.update(buffer, 0, count)
                }
                if (total == 0L) return "INDETERMINADO"
            }
            val actual = digest.digest().joinToString("") { "%02x".format(it.toInt() and 0xff) }
            if (actual == expected) "COINCIDE" else "REFERENCIA_INCOMPATIBLE"
        } catch (_: Exception) {
            "INDETERMINADO"
        }
    }

    override fun onDestroy() {
        identityWorker.shutdown()
        super.onDestroy()
    }
    companion object {
        init {
            System.loadLibrary("integrity")
        }
    }
}
