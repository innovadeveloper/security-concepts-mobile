plugins {
    id("com.android.library") version "9.1.0"
    `maven-publish`
}

group = "io.adjoe.protections"
version = "0.1.0"

android {
    namespace = "io.adjoe.protections"
    compileSdk = 36
    defaultConfig {
        minSdk = 29
        consumerProguardFiles("consumer-rules.pro")
        ndk { abiFilters += listOf("armeabi-v7a", "arm64-v8a") }
        externalNativeBuild { cmake {
            cppFlags += "-std=c++17"
            // Always pass both values: otherwise CMake can retain an earlier build's paths.
            val opensslDir = providers.gradleProperty("adjoeOpenSslDir").orNull ?: ""
            val caHeader = providers.gradleProperty("adjoeCaHeader").orNull ?: ""
            val integrityReferenceDir = providers.gradleProperty("adjoeIntegrityReferenceDir").orNull ?: ""
            val armv7ReferenceDir = providers.gradleProperty("adjoeArmv7IntegrityReferenceDir").orNull ?: ""
            arguments += "-DADJOE_OPENSSL_DIR=$opensslDir"
            arguments += "-DADJOE_CA_HEADER=$caHeader"
            arguments += "-DADJOE_INTEGRITY_REFERENCE_DIR=$integrityReferenceDir"
            arguments += "-DADJOE_ARMV7_INTEGRITY_REFERENCE_DIR=$armv7ReferenceDir"
        } }
    }
    externalNativeBuild { cmake { path = file("src/main/cpp/CMakeLists.txt") } }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    publishing { singleVariant("release") }
}

kotlin { compilerOptions { jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17 } }

dependencies { testImplementation("junit:junit:4.13.2") }

afterEvaluate {
    publishing {
        publications {
            create<MavenPublication>("release") {
                groupId = "io.adjoe.protections"
                artifactId = "security-android"
                version = project.version.toString()
                from(components["release"])
            }
        }
        repositories { maven { name = "localSdk"; url = uri(layout.buildDirectory.dir("repository")) } }
    }
}
