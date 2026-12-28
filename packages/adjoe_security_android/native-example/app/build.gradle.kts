plugins { id("com.android.application") }

android {
    namespace = "io.example.securitydemo"
    compileSdk = 36
    defaultConfig {
        applicationId = "io.example.securitydemo"
        minSdk = 29
        targetSdk = 36
        versionCode = 1
        versionName = "0.1"
        ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a") }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    // Publish to the local development repository before building this example.
    implementation("io.adjoe.protections:security-android:0.1.0")
}
