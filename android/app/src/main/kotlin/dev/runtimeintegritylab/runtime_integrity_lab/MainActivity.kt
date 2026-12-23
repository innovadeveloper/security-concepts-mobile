package dev.runtimeintegritylab.runtime_integrity_lab

import io.flutter.embedding.android.FlutterActivity

class MainActivity : FlutterActivity() {
    companion object {
        init {
            System.loadLibrary("integrity")
        }
    }
}
