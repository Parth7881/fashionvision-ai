plugins {
    id("com.android.application")
}

android {
    namespace = "ai.fashionvision.stationprobe"
    compileSdk = 36

    defaultConfig {
        applicationId = "ai.fashionvision.stationprobe.debug"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "0.1-diagnostics"
        testInstrumentationRunner = "ai.fashionvision.stationprobe.LensCheck"
    }

    sourceSets {
        getByName("test").java.srcDir("src/checks/java")
        getByName("androidTest").java.srcDir("src/checks/java")
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

// Debug-only probe: no release variant, no signing surface.
androidComponents {
    beforeVariants(selector().withBuildType("release")) { variant ->
        variant.enable = false
    }
}

dependencies {
    implementation("androidx.camera:camera-camera2:1.5.3")
    implementation("androidx.camera:camera-lifecycle:1.5.3")
    implementation("androidx.camera:camera-view:1.5.3")
    implementation("androidx.activity:activity:1.10.1")
    testImplementation("junit:junit:4.13.2")
}
