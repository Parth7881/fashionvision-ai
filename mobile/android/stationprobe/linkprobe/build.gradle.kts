import java.io.File
import java.security.MessageDigest
import java.util.zip.ZipFile

plugins {
    id("com.android.application")
}

/**
 * Copies the five shared inferenceprobe Java sources into a generated source
 * directory, byte for byte. The originals stay in their own project: this
 * module reads them, never edits them, and never writes into a source tree.
 */
abstract class CopySharedProbeSources : DefaultTask() {

    @get:InputFiles
    abstract val sources: ConfigurableFileCollection

    @get:Input
    abstract val names: ListProperty<String>

    @get:OutputDirectory
    abstract val outputDir: DirectoryProperty

    @TaskAction
    fun copySources() {
        val expected = names.get().sorted()
        val root = outputDir.get().asFile
        val pkg = root.resolve("ai").resolve("fashionvision").resolve("inferenceprobe")

        // Only the exact files this task writes are removed. Nothing recursive.
        expected.forEach { name ->
            val stale = pkg.resolve(name)
            if (stale.exists() && !stale.delete()) {
                throw GradleException("G3 link probe: cannot refresh generated source " + name)
            }
        }
        if (!pkg.isDirectory && !pkg.mkdirs()) {
            throw GradleException("G3 link probe: cannot create the generated source directory")
        }
        requireOnly(root, "ai")
        requireOnly(root.resolve("ai"), "fashionvision")
        requireOnly(root.resolve("ai").resolve("fashionvision"), "inferenceprobe")
        val residue = listNames(pkg)
        if (residue.isNotEmpty()) {
            throw GradleException("G3 link probe: unexpected generated sources: " + residue.joinToString(","))
        }

        val available = sources.files.associateBy { it.name }
        expected.forEach { name ->
            val file = available[name]
            if (file == null || !file.isFile) {
                throw GradleException("G3 link probe: shared source is missing: " + name)
            }
            val bytes = file.readBytes()
            if (bytes.isEmpty()) {
                throw GradleException("G3 link probe: shared source is empty: " + name)
            }
            // Sharing by build only holds if the copy keeps the shared package.
            val declared = String(bytes, Charsets.UTF_8)
                .lineSequence()
                .map { it.trim() }
                .firstOrNull { it.startsWith("package ") }
            if (declared != "package ai.fashionvision.inferenceprobe;") {
                throw GradleException("G3 link probe: unexpected package declaration in " + name)
            }
            pkg.resolve(name).writeBytes(bytes)
        }

        val produced = listNames(pkg)
        if (produced != expected) {
            throw GradleException("G3 link probe: unexpected generated sources: " + produced.joinToString(","))
        }
    }

    private fun listNames(dir: File): List<String> {
        val entries = dir.listFiles()
            ?: throw GradleException("G3 link probe: cannot read " + dir.absolutePath)
        return entries.map { it.name }.sorted()
    }

    private fun requireOnly(dir: File, child: String) {
        val entries = listNames(dir)
        if (entries != listOf(child)) {
            throw GradleException(
                "G3 link probe: unexpected entries in " + dir.absolutePath + ": " + entries.joinToString(",")
            )
        }
    }
}

/**
 * Extracts the two pinned raw .tflite submodels from the verified
 * pose_landmarker_lite.task archive and the pinned parity fixture into a
 * generated assets directory. Archive, both members and the fixture are pinned
 * by SHA-256; a missing or changed input fails the build. Asset paths are kept
 * identical to the sibling probe: *.tflite under models/ and pose.bin.
 */
abstract class ExtractPinnedModels : DefaultTask() {

    @get:InputFile
    abstract val archive: RegularFileProperty

    @get:InputFile
    abstract val fixture: RegularFileProperty

    @get:Input
    abstract val fixtureSha256: Property<String>

    @get:Input
    abstract val archiveSha256: Property<String>

    @get:Input
    abstract val members: MapProperty<String, String>

    @get:OutputDirectory
    abstract val outputDir: DirectoryProperty

    @TaskAction
    fun extract() {
        val zip = archive.get().asFile
        if (!zip.isFile) {
            throw GradleException("G3 link probe: pinned archive is missing: " + zip.absolutePath)
        }
        val actualArchive = sha256(zip.readBytes())
        val expectedArchive = archiveSha256.get()
        if (!actualArchive.equals(expectedArchive, ignoreCase = true)) {
            throw GradleException(
                "G3 link probe: archive SHA-256 mismatch (expected " + expectedArchive + ", got " + actualArchive + ")"
            )
        }

        val fixtureFile = fixture.get().asFile
        if (!fixtureFile.isFile) {
            throw GradleException("G3 link probe: pinned fixture is missing: " + fixtureFile.absolutePath)
        }
        val fixtureBytes = fixtureFile.readBytes()
        val actualFixture = sha256(fixtureBytes)
        val expectedFixture = fixtureSha256.get()
        if (!actualFixture.equals(expectedFixture, ignoreCase = true)) {
            throw GradleException(
                "G3 link probe: fixture SHA-256 mismatch (expected " + expectedFixture + ", got " + actualFixture + ")"
            )
        }

        val root = outputDir.get().asFile
        val models = root.resolve("models")
        val memberNames = members.get().keys.sorted()

        // Only the exact files this task writes are removed. Nothing recursive.
        memberNames.forEach { name ->
            val stale = models.resolve(name)
            if (stale.exists() && !stale.delete()) {
                throw GradleException("G3 link probe: cannot refresh generated asset " + name)
            }
        }
        val fixtureOut = root.resolve("pose.bin")
        if (fixtureOut.exists() && !fixtureOut.delete()) {
            throw GradleException("G3 link probe: cannot refresh the generated fixture asset")
        }
        if (!models.isDirectory && !models.mkdirs()) {
            throw GradleException("G3 link probe: cannot create the generated asset directory")
        }
        val residue = listNames(models)
        if (residue.isNotEmpty()) {
            throw GradleException("G3 link probe: unexpected generated assets: " + residue.joinToString(","))
        }
        val top = listNames(root)
        if (top != listOf("models")) {
            throw GradleException("G3 link probe: unexpected generated asset entries: " + top.joinToString(","))
        }

        ZipFile(zip).use { archiveFile ->
            members.get().forEach { (name, pinnedHash) ->
                val entry = archiveFile.getEntry(name)
                    ?: throw GradleException("G3 link probe: archive member missing: " + name)
                val bytes = archiveFile.getInputStream(entry).use { it.readBytes() }
                if (bytes.isEmpty()) {
                    throw GradleException("G3 link probe: archive member is empty: " + name)
                }
                val memberHash = sha256(bytes)
                if (!memberHash.equals(pinnedHash, ignoreCase = true)) {
                    throw GradleException(
                        "G3 link probe: member SHA-256 mismatch for " + name +
                            " (expected " + pinnedHash + ", got " + memberHash + ")"
                    )
                }
                models.resolve(name).writeBytes(bytes)
            }
        }
        fixtureOut.writeBytes(fixtureBytes)

        val produced = listNames(root)
        if (produced != listOf("models", "pose.bin")) {
            throw GradleException("G3 link probe: unexpected generated asset entries: " + produced.joinToString(","))
        }
        val producedModels = listNames(models)
        if (producedModels != memberNames) {
            throw GradleException("G3 link probe: unexpected generated assets: " + producedModels.joinToString(","))
        }
    }

    private fun listNames(dir: File): List<String> {
        val entries = dir.listFiles()
            ?: throw GradleException("G3 link probe: cannot read " + dir.absolutePath)
        return entries.map { it.name }.sorted()
    }

    private fun sha256(bytes: ByteArray): String {
        val digest = MessageDigest.getInstance("SHA-256").digest(bytes)
        val out = StringBuilder(digest.size * 2)
        for (b in digest) {
            out.append(String.format("%02X", b))
        }
        return out.toString()
    }
}

// Fixed paths and pins, reused unchanged from the inferenceprobe sibling
// script. rootProject is mobile/android/stationprobe, the same depth as the
// sibling root, so these resolve to the same verified files.
// Do not relax them; regenerate instead.
val pinnedArchive = rootProject.file("../../../measurement/models/pose_landmarker_lite.task")
val pinnedArchiveSha256 = "59929E1D1EE95287735DDD833B19CF4AC46D29BC7AFDDBBF6753C459690D574A"
// Local-only parity fixture; its digest is also pinned in PoseCheck.FIXTURE_SHA256.
val pinnedFixture = rootProject.file("../../../tmp/fv215/pose.bin")
val pinnedFixtureSha256 = "bc2a90ae7dc493198e50b074416cdbc7703ac0cfab0003ebfc74c427654b3f7f"
val pinnedMembers = mapOf(
    "pose_detector.tflite" to "46837EB883E6EC75B52C5F5FF6A9B78BD35E66C13F95E8C3566C582D146CB1D9",
    "pose_landmarks_detector.tflite" to "AD6CFD3C903EB31A4EE788B809E45ECF9FA69923B69B9F3F2D9AE616FF433E58"
)

// Five reviewed sources only, no replay fixtures or expected values here.
val sharedJavaDir = rootProject.file("../inferenceprobe/app/src/main/java/ai/fashionvision/inferenceprobe")
val sharedJavaNames = listOf("LinkedRunner.java", "PoseCheck.java", "PosePipeline.java", "TensorValidation.java", "Torso.java")

// Test APK only. Render in memory from the same public drawing code as the desktop.
// No Gallery files, recording, local display directory or customer data are build inputs.
abstract class RenderBoardTest : Exec() {
    @get:OutputDirectory abstract val outputDir: DirectoryProperty
}
val renderBoards = tasks.register<RenderBoardTest>("renderBoardTest") {
    val projectDir = rootProject.file("../../..")
    workingDir(projectDir)
    inputs.files(projectDir.resolve("measurement/torso_fixture.py"), projectDir.resolve("measurement/station.py"))
    inputs.file(projectDir.resolve("measurement/object_fixture.py"))
    outputs.upToDateWhen { false }
    val python = projectDir.resolve("measurement/.venv/Scripts/python.exe")
    commandLine(python.absolutePath, "-B", "-c", """
from measurement.torso_fixture import board
from measurement.object_fixture import render, CASES
from pathlib import Path
import sys, cv2, hashlib
folder=Path(sys.argv[1])
folder.mkdir(parents=True, exist_ok=True)
objects = {f'obj{i:02d}.jpg':render(i) for i in range(len(CASES))}
if hashlib.sha256(b''.join(objects.values())).hexdigest()!='f21bb8b89511d7ec90f6287b5134083d1369f16e009731ab4d0a140d070962f3':
    raise ValueError('Object fixtures changed')
allowed = {'front.png', 'side.png', *objects}
if any(f.name not in allowed or f.is_symlink() for f in folder.iterdir()):
    raise ValueError('Unexpected board test file')
for i,(name,pin) in enumerate([
    ('front.png','0187d7b90534281d9aa3124283b06af591e8e14b4e4b34dc63020de31c8f9034'),
    ('side.png','b3908cbcbfa0548dc1b5f94e6060c25c7c5df9ed6b5955165d0e43041ea6d645')]):
    data=cv2.imencode('.png',board(i))[1].tobytes()
    if hashlib.sha256(data).hexdigest()!=pin: raise ValueError('Board changed')
    (folder/name).write_bytes(data)
for name, data in objects.items():
    (folder/name).write_bytes(data)
    """.trimIndent())
    doFirst { args(outputDir.get().asFile.absolutePath) }
}

val surfaceLab = providers.gradleProperty("fvSurfaceLab").orNull == "true"
if (surfaceLab) {
    val reader = tasks.register<Sync>("syncSectionReader") {
        from(rootProject.file("depthprobe/src/main/java")) {
            include(listOf("ArCoreSections", "DepthImages", "DepthPatch", "DepthRun", "DepthGrid",
                "SectionSurface", "SingleLensStudy").map { "**/$it.java" })
        }
        into(layout.buildDirectory.dir("generated/study/java"))
    }
    tasks.named("preBuild").configure { dependsOn(reader) }
}

android {
    namespace = "ai.fashionvision.linkprobe"
    compileSdk = 36

    defaultConfig {
        applicationId = "ai.fashionvision.linkprobe.debug"
        minSdk = 26
        targetSdk = 36
        versionCode = 5
        versionName = "0.5-g3-link"
        // Deliberate, separate diagnostic build. Never enable from an Intent.
        val trial = providers.gradleProperty("fvSupervisedTrial").orNull == "true"
        val metric = providers.gradleProperty("fvMetricLab").orNull == "true"
        require(!metric || trial) { "Metric lab requires the supervised debug build" }
        buildConfigField("boolean", "METRIC_LAB", metric.toString())
        // Fixed station geometry only. No wearer inputs or runtime Intent overrides.
        val station = providers.gradleProperty("fvStation").orNull
        require(station == null || metric && station.matches(Regex("P?[0-9]{1,5}(,[0-9]{1,5}){4}"))) {
            "Use five positive survey values in the supervised metric lab only"
        }
        buildConfigField("String", "STATION", "\"" + (station ?: "") + "\"")
        // Reviewed public charts only. The backend compiles display labels
        // and exact intervals. No capture data, DB credentials or live stock.
        val chart = providers.gradleProperty("fvPublicChart").orNull
        require(chart == null || metric && chart.isNotBlank())
        val bands = if (metric) {
            val snapshot = providers.exec {
                workingDir(rootProject.file("../../.."))
                commandLine("python", "-B", "backend/lab_chart.py")
                if (chart != null) args(chart)
            }.standardOutput.asText.get().trim()
            require(snapshot.length <= 10000 && snapshot.matches(Regex("[A-Za-z0-9 &./_+,;|~-]+")))
            snapshot
        } else ""
        buildConfigField("String", "LAB_BANDS", "\"" + bands + "\"")
        buildConfigField("boolean", "SUPERVISED_TRIAL", trial.toString())
        if (trial) applicationIdSuffix = if (metric) ".metriclab" else ".trial"
        manifestPlaceholders["probeLabel"] = if (metric) "Measurement Lab" else if (trial) "Outline Check" else "Link Probe"
        if (surfaceLab) {
            require(trial && !metric && station == null) { "Use a separate supervised surface build" }
            applicationIdSuffix = ".surface"
            minSdk = 27
            manifestPlaceholders["probeLabel"] = "Section Check"
        }
        testInstrumentationRunner = "ai.fashionvision.inferenceprobe.BoardCheck"
        ndk {
            abiFilters += listOf("arm64-v8a")
        }
    }

    buildFeatures { buildConfig = true }
    if (surfaceLab) {
        sourceSets.getByName("debug").apply {
            manifest.srcFile("src/surface/AndroidManifest.xml")
            java.directories.add("src/surface/java")
            java.directories.add(layout.buildDirectory.dir("generated/study/java").get().asFile.path)
        }
        sourceSets.getByName("test").java.directories.add("src/surfaceTest/java")
    }

    // An unsurveyed metric build is exclusively for camera-free fixtures.
    if (providers.gradleProperty("fvMetricLab").orNull == "true"
        && !providers.gradleProperty("fvStation").isPresent) {
        sourceSets.getByName("debug").manifest.srcFile("src/offlineLab/AndroidManifest.xml")
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    androidResources {
        // Keep the generated flatbuffers byte-exact and cheap to read.
        noCompress += "tflite"
    }
}

androidComponents {
    // Debug-only probe: no release variant, no signing surface.
    beforeVariants(selector().withBuildType("release")) { variant ->
        variant.enable = false
    }

    onVariants { variant ->
        variant.androidTest?.sources?.assets?.addGeneratedSourceDirectory(renderBoards, RenderBoardTest::outputDir)
        val suffix = variant.name.replaceFirstChar { it.uppercase() }

        val extract = tasks.register<ExtractPinnedModels>("extract" + suffix + "PinnedModels") {
            archive.set(pinnedArchive)
            archiveSha256.set(pinnedArchiveSha256)
            fixture.set(pinnedFixture)
            fixtureSha256.set(pinnedFixtureSha256)
            members.set(pinnedMembers)
        }
        variant.sources.assets?.addGeneratedSourceDirectory(extract, ExtractPinnedModels::outputDir)

        val shared = tasks.register<CopySharedProbeSources>("copy" + suffix + "SharedProbeSources") {
            sources.from(sharedJavaNames.map { sharedJavaDir.resolve(it) })
            names.set(sharedJavaNames)
        }
        // Generated directories are additive: this module's own src/main/java
        // (FrameRgb, EmptySession, RunGate, ProbeActivity) still compiles.
        variant.sources.java?.addGeneratedSourceDirectory(shared, CopySharedProbeSources::outputDir)
    }
}

dependencies {
    if (surfaceLab) implementation("com.google.ar:core:1.58.0")
    implementation("org.opencv:opencv:4.12.0")
    implementation("androidx.camera:camera-camera2:1.5.3")
    implementation("androidx.camera:camera-lifecycle:1.5.3")
    implementation("androidx.camera:camera-view:1.5.3")
    implementation("androidx.activity:activity:1.10.1")
    // CPU-only LiteRT runtime (no Play services delivery, no MediaPipe Tasks).
    implementation("com.google.ai.edge.litert:litert:2.3.0") {
        exclude(group = "com.google.android.play", module = "ai-delivery")
    }
    testImplementation("junit:junit:4.13.2")
}
