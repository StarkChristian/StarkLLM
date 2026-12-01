plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
}

android {
    namespace = "com.starkllm.app"
    // the current AndroidX libraries need 37 to compile; the app keeps the behaviour of Android 16 (targetSdk)
    compileSdk = 37

    defaultConfig {
        applicationId = "com.starkllm.app"
        minSdk = 29
        targetSdk = 36
        versionCode = 4
        versionName = "0.4.0"
        // "Look with me" (docs/phone-helper.md, stage 2) is experimental: it is in a build only with
        // -PSTARKLLM_LOOK_WITH_ME=1, and then still off until the user turns it on in the settings
        buildConfigField("boolean", "LOOK_WITH_ME", lookWithMe().toString())
    }

    // The screen-sharing service and its permission are in the manifest only of a build with "Look with me": a build
    // without it declares no foreground service of the type mediaProjection (Google Play asks for a declaration and a
    // video for that type).
    if (lookWithMe()) {
        sourceSets.getByName("release").manifest.srcFile("src/look/AndroidManifest.xml")
        sourceSets.getByName("debug").manifest.srcFile("src/lookDebug/AndroidManifest.xml")
    }

    // Debug builds only: one fixed test key (password "android", Android's usual debug key), so that a test build from
    // CI installs over the one before. The store version is signed with the owner's own key (Play App Signing).
    signingConfigs {
        getByName("debug") {
            storeFile = file("debug.keystore")
            storePassword = "android"
            keyAlias = "androiddebugkey"
            keyPassword = "android"
        }
        // Google Play: the owner's upload key, only on the owner's PC (docs/android-companion.md, "Release on Google
        // Play"). Without STARKLLM_UPLOAD_STORE (CI, other PCs) the release bundle stays unsigned, as before.
        uploadKeystore()?.let { store ->
            create("upload") {
                storeFile = store
                storePassword = secret("STARKLLM_UPLOAD_STORE_PASSWORD")
                keyAlias = secret("STARKLLM_UPLOAD_KEY_ALIAS") ?: "upload"
                keyPassword = secret("STARKLLM_UPLOAD_KEY_PASSWORD") ?: secret("STARKLLM_UPLOAD_STORE_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            signingConfigs.findByName("upload")?.let { signingConfig = it }
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
        debug {
            applicationIdSuffix = ".debug"
            // the commit a test build is from ("0.4.0-debug+1207480"): adb shell dumpsys package com.starkllm.app.debug
            // shows it, and so does Settings > About. CI gives it (STARKLLM_COMMIT); a local build says only "-debug".
            versionNameSuffix = "-debug" + (secret("STARKLLM_COMMIT")?.take(7)?.let { "+$it" } ?: "")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    // the app has the languages of the desktop app (frontend/src/i18n)
    androidResources {
        localeFilters += listOf("en", "de", "es", "fr", "it", "tr", "ar", "fa", "zh-rCN", "ja")
    }

    // Robolectric runs the screens' tests on the JVM, with the app's resources and real drawing (screenshots)
    testOptions {
        unitTests {
            isIncludeAndroidResources = true
            all { test ->
                test.systemProperty("robolectric.graphicsMode", "NATIVE")
                test.systemProperty("screens.out", layout.buildDirectory.dir("outputs/screens").get().asFile.absolutePath)
                test.maxHeapSize = "2g"
            }
        }
    }

    packaging {
        resources.excludes += "/META-INF/{AL2.0,LGPL2.1}"
    }
}

dependencies {
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.ui.tooling.preview)
    implementation(libs.compose.material3)
    implementation(libs.compose.material.icons)
    implementation(libs.activity.compose)
    implementation(libs.lifecycle.viewmodel.compose)
    implementation(libs.lifecycle.runtime.compose)
    implementation(libs.okhttp)
    implementation(libs.serialization.json)
    implementation(libs.camerax.camera2)
    implementation(libs.camerax.lifecycle)
    implementation(libs.camerax.view)
    implementation(libs.zxing.core)
    implementation(libs.biometric)
    implementation(libs.fragment.ktx)
    implementation(libs.work.runtime)
    implementation(libs.window)
    debugImplementation(libs.compose.ui.tooling)
    // the screens' tests (src/test, Robolectric) need Compose's test activity in the debug build only
    debugImplementation(libs.compose.ui.test.manifest)

    testImplementation(libs.junit)
    testImplementation(libs.coroutines.core)
    testImplementation(libs.okhttp.mockwebserver)
    testImplementation(libs.okhttp.tls)
    testImplementation(platform(libs.compose.bom))
    testImplementation(libs.compose.ui.test.junit4)
    testImplementation(libs.robolectric)
    testImplementation(libs.androidx.test.core)
    testImplementation(libs.androidx.test.junit)
}

/** A setting for signing: a Gradle property (-P or ~/.gradle/gradle.properties) or an environment variable of the same name */
fun secret(name: String): String? = providers.gradleProperty(name).orNull ?: providers.environmentVariable(name).orNull

/** "Look with me" is built in (experimental; off by default) */
fun lookWithMe(): Boolean = secret("STARKLLM_LOOK_WITH_ME") == "1"

/** The owner's upload keystore, when its path is given and the file is there */
fun uploadKeystore(): File? = secret("STARKLLM_UPLOAD_STORE")?.let { file(it) }?.takeIf { it.isFile }
