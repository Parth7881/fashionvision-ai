plugins {
    id("com.android.application")
}

android {
    namespace = "ai.fashionvision.depthprobe"
    compileSdk = 36
    defaultConfig {
        applicationId = "ai.fashionvision.depthprobe.debug"
        minSdk = 27
        targetSdk = 36
        versionCode = 12
        versionName = "0.12-diagnostics"
        ndk { abiFilters += "arm64-v8a" }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

androidComponents {
    beforeVariants(selector().withBuildType("release")) { it.enable = false }
}

dependencies {
    implementation("com.google.ar:core:1.58.0")
    testImplementation("junit:junit:4.13.2")
}
