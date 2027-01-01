import java.util.Base64
import java.security.MessageDigest

plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

// The developer walkthrough has its own package. Never install it over a store.
val walkthrough = providers.gradleProperty("target").orNull
    ?.replace('\\', '/')?.endsWith("tool/walkthrough.dart") == true

// One switch for Dart and Android. Keep all camera code and assets out of
// ordinary builds. The optional survey is fixed at build time, never in an intent.
val flags = providers.gradleProperty("dart-defines").orNull.orEmpty()
    .split(',').map { String(Base64.getDecoder().decode(it)) }
val depthStore = "FV_STORE_DEPTH=true" in flags
val cameraTrial = depthStore || "FV_STORE_CAMERA=true" in flags
val survey = providers.gradleProperty("fvStation").orNull.orEmpty()
if (providers.gradleProperty("target").orNull?.endsWith("store_release.dart") == true) {
    val managed = flags.filter { it.startsWith("FV_STATION_SURVEY=") }
    require(if (depthStore) managed == listOf("FV_STATION_SURVEY=$survey")
            else managed.isEmpty() && survey.isEmpty()) { "Managed station survey mismatch" }
}
if (depthStore) {
    require(survey.isNotEmpty() && "FV_STORE_CAMERA=true" !in flags &&
        flags.count { it.startsWith("FV_STORE_DEPTH=") } == 1) {
        "A depth station needs its own survey and cannot mix with trial mode"
    }
}
if (cameraTrial) {
    require(!walkthrough && (survey.isEmpty() || survey.matches(Regex("[1-9][0-9]{0,4}(,[1-9][0-9]{0,4}){4}"))))
}

android {
    namespace = "ai.fashionvision.store"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        applicationId = "ai.fashionvision.store"
        manifestPlaceholders["storeLabel"] = if (walkthrough) "FashionVision Demo" else "FashionVision.AI"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = if (cameraTrial) maxOf(26, flutter.minSdkVersion) else flutter.minSdkVersion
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
            applicationIdSuffix = if (cameraTrial) ".cameratrial" else if (walkthrough) ".walkthrough" else ".debug"
            versionNameSuffix = "-dev"
        }
    }
    if (cameraTrial) {
        buildFeatures { buildConfig = true }
        defaultConfig.testInstrumentationRunner = "ai.fashionvision.inferenceprobe.StoreReplay"
        sourceSets.getByName("androidTest").java.srcDir("src/storeCameraTest/java")
        defaultConfig.buildConfigField("String", "SURVEY", "\"" + survey + "\"")
        defaultConfig.buildConfigField("boolean", "STORE_DEPTH", depthStore.toString())
        sourceSets.getByName("debug") {
            java.srcDir("src/storeCamera/java")
            manifest.srcFile(if (survey.isEmpty()) "src/storeCamera/offline.xml" else "src/storeCamera/AndroidManifest.xml")
        }
        if (depthStore) sourceSets.getByName("release") {
            java.srcDir("src/storeCamera/java")
            manifest.srcFile("src/storeCamera/AndroidManifest.xml")
        }
        androidResources { noCompress += "tflite" }
    } else sourceSets.getByName("main").java.srcDir("src/noCamera/java")
}

if (cameraTrial) {
    androidComponents.beforeVariants {
        if (it.buildType != "debug" && !(depthStore && it.buildType == "release")) it.enable = false
    }
    val generateReplay = tasks.register<Exec>("generateStoreReplay") {
        val projectDir = rootProject.file("../..")
        workingDir(projectDir)
        val output = layout.buildDirectory.dir("generated/storeCameraTest/fixtures").get().asFile
        outputs.dir(output)
        outputs.upToDateWhen { false }
        commandLine(projectDir.resolve("measurement/.venv/Scripts/python.exe"), "-B", "-c", """
from measurement.fit_replay import generated
from pathlib import Path
import sys
out=Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
files={'missing.rgb':0,'front.rgb':1,'side.rgb':3}
if any(p.is_symlink() or p.name not in files for p in out.iterdir()): raise ValueError('unexpected fixture')
for name,idx in files.items(): (out/name).write_bytes(generated(0,idx,True))
        """.trimIndent(), output)
    }
    android.sourceSets.getByName("androidTest").assets.srcDir(
        layout.buildDirectory.dir("generated/storeCameraTest/fixtures").get().asFile)
    tasks.matching { it.name == "mergeDebugAndroidTestAssets" }.configureEach { dependsOn(generateReplay) }
    val shared = tasks.register<Sync>("syncCameraSources") {
        into(layout.buildDirectory.dir("generated/storeCamera/java"))
        from(rootProject.file("stationprobe/linkprobe/src/main/java")) {
            include(listOf("BoardPair", "BodySection", "DisplayBoard", "EmptySession",
                "FieldTrial", "FrameRgb", "OutlinePair", "StationScale", "StopReason",
                "WallStrips").map { "**/$it.java" })
        }
        from(rootProject.file("inferenceprobe/app/src/main/java")) {
            include(listOf("LinkedRunner", "PoseCheck", "PosePipeline", "TensorValidation",
                "Torso").map { "**/$it.java" })
        }
    }
    val archive = rootProject.file("../../measurement/models/pose_landmarker_lite.task")
    val fixture = rootProject.file("../../tmp/fv215/pose.bin")
    val models = tasks.register<Sync>("syncCameraModels") {
        into(layout.buildDirectory.dir("generated/storeCamera/assets"))
        from(zipTree(archive)) {
            include("pose_detector.tflite", "pose_landmarks_detector.tflite")
            into("models")
        }
        from(fixture)
        doFirst {
            for ((input, expected) in listOf(
                archive to "59929E1D1EE95287735DDD833B19CF4AC46D29BC7AFDDBBF6753C459690D574A",
                fixture to "bc2a90ae7dc493198e50b074416cdbc7703ac0cfab0003ebfc74c427654b3f7f"
            )) {
                val actual = MessageDigest.getInstance("SHA-256").digest(input.readBytes())
                    .joinToString("") { "%02x".format(it) }
                check(actual.equals(expected, ignoreCase = true)) { "Invalid camera input" }
            }
        }
    }
    android.sourceSets.getByName("main").apply {
        java.srcDir(layout.buildDirectory.dir("generated/storeCamera/java").get().asFile)
        assets.srcDir(layout.buildDirectory.dir("generated/storeCamera/assets").get().asFile)
    }
    tasks.named("preBuild").configure { dependsOn(shared, models) }
    dependencies {
        implementation("androidx.camera:camera-camera2:1.5.3")
        implementation("androidx.camera:camera-lifecycle:1.5.3")
        implementation("androidx.camera:camera-view:1.5.3")
        implementation("org.opencv:opencv:4.12.0")
        implementation("com.google.ai.edge.litert:litert:2.3.0") {
            exclude(group = "com.google.android.play", module = "ai-delivery")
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
