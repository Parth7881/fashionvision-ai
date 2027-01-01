plugins {
    id("com.android.application")
}

android {
    namespace = "ai.fashionvision.gridprobe"
    compileSdk = 36
    defaultConfig {
        applicationId = "ai.fashionvision.gridprobe.debug"
        minSdk = 30
        targetSdk = 36
        versionCode = 11
        versionName = "0.11-grid"
        ndk { abiFilters += "arm64-v8a" }
        testInstrumentationRunner = "ai.fashionvision.gridprobe.GridCheck"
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
    implementation("org.opencv:opencv:4.12.0")
    implementation("androidx.camera:camera-camera2:1.5.3")
    implementation("androidx.camera:camera-lifecycle:1.5.3")
    implementation("androidx.camera:camera-view:1.5.3")
    implementation("androidx.activity:activity:1.10.1")
    testImplementation("junit:junit:4.13.2")
}
