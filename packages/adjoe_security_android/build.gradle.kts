plugins {
    id("com.android.library") version "9.1.0"
    `maven-publish`
}

group = "io.adjoe.protections"
version = "0.1.0"

// Levels offered to consumer apps; see compat.versions.toml.
val compatMinSdk = compat.versions.minSdk.get().toInt()
require(compatMinSdk >= 24) { "minSdk below 24 is not supported by the SDK sources" }
val compatJvmTarget = compat.versions.jvmTarget.get()
val compatKotlin = org.jetbrains.kotlin.gradle.dsl.KotlinVersion.fromVersion(compat.versions.kotlinLanguage.get())

android {
    namespace = "io.adjoe.protections"
    compileSdk = compat.versions.compileSdk.get().toInt()
    defaultConfig {
        minSdk = compatMinSdk
        aarMetadata { minCompileSdk = compat.versions.consumerMinCompileSdk.get().toInt() }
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
        sourceCompatibility = JavaVersion.toVersion(compatJvmTarget)
        targetCompatibility = JavaVersion.toVersion(compatJvmTarget)
    }
    publishing { singleVariant("release") }
}

kotlin {
    coreLibrariesVersion = compat.versions.kotlinStdlib.get()
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.fromTarget(compatJvmTarget)
        languageVersion = compatKotlin
        apiVersion = compatKotlin
        freeCompilerArgs.add("-Xmetadata-version=${compat.versions.kotlinMetadata.get()}")
    }
}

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
