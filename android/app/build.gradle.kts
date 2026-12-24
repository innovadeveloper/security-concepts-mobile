plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

android {
    namespace = "dev.runtimeintegritylab.runtime_integrity_lab"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = "28.2.13676358"

    externalNativeBuild {
        cmake {
            version = "3.22.1"
            path = file("src/main/cpp/CMakeLists.txt")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        ndk {
            abiFilters += "arm64-v8a"
        }
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "dev.runtimeintegritylab.runtime_integrity_lab"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        // Uses the version code from pubspec.yaml. When using split APKs, 1000 * ABI_VERSION
        // is added automatically by Flutter. (https://developer.android.com/studio/build/configure-apk-splits#configure-APK-versions)
        // You can force using the value of versionCode by specifying the `-P force-version-code-ignoring-abi=true`
        // flag during build.
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    buildTypes {
        debug {
            externalNativeBuild { cmake { arguments += "-DINTEGRITY_REFERENCE_VARIANT=debug" } }
        }
        release {
            externalNativeBuild { cmake { arguments += "-DINTEGRITY_REFERENCE_VARIANT=release" } }
            // TODO: Add your own signing config for the release build.
            // Signing with the debug keys for now, so `flutter run --release` works.
            signingConfig = signingConfigs.getByName("debug")
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}

// Compare generated reference headers with the target ELF actually packaged in
// the debug APK. A failing finalizer also fails assembleDebug/Flutter builds.
val verifyDebugIntegrityReferences = tasks.register<Exec>("verifyDebugIntegrityReferences") {
    val apk = layout.buildDirectory.file("outputs/apk/debug/app-debug.apk")
    inputs.file(apk)
    inputs.files(fileTree("src/main/cpp/integrity/generated") { include("*_reference.h") })
    outputs.upToDateWhen { false }
    workingDir(rootProject.projectDir.parentFile)
    commandLine("python3", "tools/build/verify_debug_references.py", apk.get().asFile.absolutePath)
}

tasks.matching { it.name == "assembleDebug" }.configureEach {
    finalizedBy(verifyDebugIntegrityReferences)
}

val verifyReleaseIntegrityReferences = tasks.register<Exec>("verifyReleaseIntegrityReferences") {
    val apk = layout.buildDirectory.file("outputs/apk/release/app-release.apk")
    inputs.file(apk)
    inputs.files(fileTree("src/main/cpp/integrity/generated/release") { include("*_reference.h") })
    outputs.upToDateWhen { false }
    workingDir(rootProject.projectDir.parentFile)
    commandLine("python3", "tools/build/verify_debug_references.py", apk.get().asFile.absolutePath, "--variant", "release")
}

tasks.matching { it.name == "assembleRelease" }.configureEach {
    finalizedBy(verifyReleaseIntegrityReferences)
}
