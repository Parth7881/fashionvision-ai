import java.security.MessageDigest
import java.util.zip.ZipFile

plugins {
    id("com.android.application")
}

// Compile only Link Probe's Android-free packer. Never bring in its camera activity or assets.
abstract class StageFramePacker : DefaultTask() {
    @get:InputFile abstract val source: RegularFileProperty
    @get:OutputDirectory abstract val outputDir: DirectoryProperty

    @TaskAction
    fun stage() {
        val dir = outputDir.get().asFile
        dir.mkdirs()
        val target = dir.resolve("FrameRgb.java")
        check(dir.listFiles().orEmpty().all { it == target && it.isFile }) {
            "Unexpected generated source in FrameRgb directory"
        }
        source.get().asFile.copyTo(target, overwrite = true)
    }
}

/**
 * Extracts the two pinned raw .tflite submodels from the verified
 * pose_landmarker_lite.task archive into a generated assets directory.
 * The archive and every extracted member are pinned by SHA-256; a missing or
 * changed input fails the build. Nothing is written into the source tree.
 */
abstract class ExtractPinnedModels : DefaultTask() {

    @get:InputFile
    abstract val archive: RegularFileProperty

    @get:InputFile
    abstract val fixture: RegularFileProperty

    @get:InputFile
    abstract val outlines: RegularFileProperty

    @get:Input
    abstract val fixtureSha256: Property<String>

    @get:Optional
    @get:InputFile
    abstract val walls: RegularFileProperty

    @get:Optional
    @get:Input
    abstract val wallsSha256: Property<String>

    @get:Optional
    @get:Input
    abstract val wallsRoot: Property<String>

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
            throw GradleException("G3 probe: pinned archive is missing: " + zip.absolutePath)
        }
        val actualArchive = sha256(zip.readBytes())
        val expectedArchive = archiveSha256.get()
        if (!actualArchive.equals(expectedArchive, ignoreCase = true)) {
            throw GradleException(
                "G3 probe: archive SHA-256 mismatch (expected " + expectedArchive + ", got " + actualArchive + ")"
            )
        }

        val fixtureFile = fixture.get().asFile
        if (!fixtureFile.isFile) {
            throw GradleException("G3 probe: pinned fixture is missing: " + fixtureFile.absolutePath)
        }
        val fixtureBytes = fixtureFile.readBytes()
        val outlineBytes = outlines.get().asFile.readBytes()
        check(outlineBytes.size == 12910680 && sha256(outlineBytes).equals(
            "365d882d846b068cb5da1e747c36520bb823d7ce4c84e58c0718cc69b8570947", true
        )) { "Unexpected outline fixture" }
        val actualFixture = sha256(fixtureBytes)
        val expectedFixture = fixtureSha256.get()
        if (!actualFixture.equals(expectedFixture, ignoreCase = true)) {
            throw GradleException(
                "G3 probe: fixture SHA-256 mismatch (expected " + expectedFixture + ", got " + actualFixture + ")"
            )
        }

        // Debug-only synthetic wall input: allowlisted root, exact length, pinned digest.
        var wallBytes: ByteArray? = null
        if (walls.isPresent) {
            val wallFile = walls.get().asFile
            if (wallFile.canonicalFile.parentFile?.path != wallsRoot.get()) {
                throw GradleException("G3 probe: walls fixture is outside the allowlisted root")
            }
            if (!wallFile.isFile) {
                throw GradleException("G3 probe: pinned walls fixture is missing: " + wallFile.absolutePath)
            }
            val bytes = wallFile.readBytes()
            if (bytes.size != 9216000) {
                throw GradleException(
                    "G3 probe: walls length mismatch (expected 9216000, got " + bytes.size + ")"
                )
            }
            val actualWalls = sha256(bytes)
            val expectedWalls = wallsSha256.get()
            if (!actualWalls.equals(expectedWalls, ignoreCase = true)) {
                throw GradleException(
                    "G3 probe: walls SHA-256 mismatch (expected " + expectedWalls + ", got " + actualWalls + ")"
                )
            }
            wallBytes = bytes
        }

        // Only this task's own generated output is cleaned; no source file is touched.
        val root = outputDir.get().asFile
        if (root.exists()) {
            val stale = root.listFiles()
                ?: throw GradleException("G3 probe: cannot read the generated asset directory")
            stale.forEach { entry ->
                if (!entry.deleteRecursively()) {
                    throw GradleException("G3 probe: cannot clean the generated asset directory")
                }
            }
        }
        val target = root.resolve("models")
        if (!target.mkdirs()) {
            throw GradleException("G3 probe: cannot create the generated asset directory")
        }

        ZipFile(zip).use { archiveFile ->
            members.get().forEach { (name, pinnedHash) ->
                val entry = archiveFile.getEntry(name)
                    ?: throw GradleException("G3 probe: archive member missing: " + name)
                val bytes = archiveFile.getInputStream(entry).use { it.readBytes() }
                if (bytes.isEmpty()) {
                    throw GradleException("G3 probe: archive member is empty: " + name)
                }
                val memberHash = sha256(bytes)
                if (!memberHash.equals(pinnedHash, ignoreCase = true)) {
                    throw GradleException(
                        "G3 probe: member SHA-256 mismatch for " + name +
                            " (expected " + pinnedHash + ", got " + memberHash + ")"
                    )
                }
                target.resolve(name).writeBytes(bytes)
            }
        }

        root.resolve("pose.bin").writeBytes(fixtureBytes)
        root.resolve("outlines.bin").writeBytes(outlineBytes)
        wallBytes?.let { root.resolve("walls.bin").writeBytes(it) }
        val produced = (root.listFiles() ?: emptyArray()).map { it.name }.sorted()
        val expectedEntries = if (wallBytes == null) {
            listOf("models", "outlines.bin", "pose.bin")
        } else {
            listOf("models", "outlines.bin", "pose.bin", "walls.bin")
        }
        if (produced != expectedEntries) {
            throw GradleException("G3 probe: unexpected generated asset entries: " + produced.joinToString(","))
        }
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

// Pins verified outside this project. Do not relax them; regenerate instead.
val pinnedArchive = rootProject.file("../../../measurement/models/pose_landmarker_lite.task")
val pinnedArchiveSha256 = "59929E1D1EE95287735DDD833B19CF4AC46D29BC7AFDDBBF6753C459690D574A"
// Local-only parity fixture; its digest is also pinned in PoseCheck.FIXTURE_SHA256.
val pinnedFixture = rootProject.file("../../../tmp/fv215/pose.bin")
val pinnedFixtureSha256 = "bc2a90ae7dc493198e50b074416cdbc7703ac0cfab0003ebfc74c427654b3f7f"
// Debug-only synthetic wall replay input; the same digest is pinned in ProbeRunner.
val pinnedWalls = rootProject.file("../../../tmp/fv230/walls.bin")
val pinnedWallsSha256 = "75baa46754fbd45b5c96bb764d7e981ecb4019abf656e9082bb840684d6e3646"
val pinnedWallsRoot = rootProject.file("../../../tmp/fv230").canonicalPath
val livePacker = rootProject.file(
    "../stationprobe/linkprobe/src/main/java/ai/fashionvision/inferenceprobe/FrameRgb.java"
)
val pinnedOutlines = rootProject.file("../../../tmp/fv501/outlines.bin")
tasks.withType<Test>().configureEach {
    inputs.files(pinnedWalls, pinnedFixture, pinnedOutlines)
    systemProperty("fv.outlines", pinnedOutlines.absolutePath)
    systemProperty("fv.walls", pinnedWalls.absolutePath)
    systemProperty("fv.pose", pinnedFixture.absolutePath)
}
val pinnedMembers = mapOf(
    "pose_detector.tflite" to "46837EB883E6EC75B52C5F5FF6A9B78BD35E66C13F95E8C3566C582D146CB1D9",
    "pose_landmarks_detector.tflite" to "AD6CFD3C903EB31A4EE788B809E45ECF9FA69923B69B9F3F2D9AE616FF433E58"
)

android {
    namespace = "ai.fashionvision.inferenceprobe"
    compileSdk = 36

    defaultConfig {
        applicationId = "ai.fashionvision.inferenceprobe.debug"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "0.1-g3-probe"
        ndk {
            abiFilters += listOf("arm64-v8a")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    androidResources {
        // Keep the generated flatbuffers byte-exact and cheap to read.
        noCompress += listOf("tflite", "bin")
    }
}

androidComponents {
    // Debug-only probe: no release variant, no signing surface.
    beforeVariants(selector().withBuildType("release")) { variant ->
        variant.enable = false
    }

    onVariants { variant ->
        val suffix = variant.name.replaceFirstChar { it.uppercase() }
        val extract = tasks.register<ExtractPinnedModels>("extract" + suffix + "PinnedModels") {
            archive.set(pinnedArchive)
            archiveSha256.set(pinnedArchiveSha256)
            fixture.set(pinnedFixture)
            outlines.set(pinnedOutlines)
            fixtureSha256.set(pinnedFixtureSha256)
            members.set(pinnedMembers)
            if (variant.buildType == "debug") {
                walls.set(pinnedWalls)
                wallsSha256.set(pinnedWallsSha256)
                wallsRoot.set(pinnedWallsRoot)
            }
        }
        variant.sources.assets?.addGeneratedSourceDirectory(extract, ExtractPinnedModels::outputDir)
        val packer = tasks.register<StageFramePacker>("stage" + suffix + "FramePacker") {
            source.set(livePacker)
        }
        variant.sources.java?.addGeneratedSourceDirectory(packer, StageFramePacker::outputDir)
    }
}

dependencies {
    // CPU-only LiteRT runtime (no Play services runtime, no MediaPipe Tasks).
    implementation("com.google.ai.edge.litert:litert:2.3.0") {
        exclude(group = "com.google.android.play", module = "ai-delivery")
        exclude(group = "androidx.lifecycle", module = "lifecycle-runtime")
    }
    testImplementation("junit:junit:4.13.2")
}
