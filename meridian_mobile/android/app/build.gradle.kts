import java.util.Properties
import java.io.FileInputStream

plugins {
    id("com.android.application")
    id("kotlin-android")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

val keystoreProperties = Properties()
val keystorePropertiesFile = rootProject.file("key.properties").takeIf { it.exists() }
    ?: project.file("key.properties").takeIf { it.exists() }

val resolvedStoreFile: File? = if (keystorePropertiesFile != null) {
    keystoreProperties.load(FileInputStream(keystorePropertiesFile))
    val rawPath = keystoreProperties.getProperty("storeFile")
    if (rawPath != null) {
        val f1 = file(rawPath)
        val f2 = rootProject.file(rawPath)
        if (f1.exists()) f1 else if (f2.exists()) f2 else f1
    } else null
} else null

val hasReleaseSigning = resolvedStoreFile != null && resolvedStoreFile.exists() &&
    keystoreProperties.getProperty("keyAlias") != null
val strictReleaseSigning = System.getenv("MERIDIAN_STRICT_RELEASE_SIGNING") == "true"

android {
    namespace = "com.meridian.meridian_mobile"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        applicationId = "com.meridian.meridian_mobile"
        // You can update the following values to match your application needs.
        // Require Android 6.0+ (API 23) for robust audio/mic/camera permissions
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    signingConfigs {
        if (hasReleaseSigning) {
            create("release") {
                keyAlias = keystoreProperties.getProperty("keyAlias")
                keyPassword = keystoreProperties.getProperty("keyPassword")
                storeFile = resolvedStoreFile
                storePassword = keystoreProperties.getProperty("storePassword")
            }
        }
    }

    buildTypes {
        release {
            if (hasReleaseSigning && signingConfigs.findByName("release") != null) {
                signingConfig = signingConfigs.getByName("release")
            } else if (strictReleaseSigning) {
                throw org.gradle.api.GradleException(
                    "Missing release signing config (android/key.properties). Refusing debug-signed release build in strict/CI mode."
                )
            } else {
                logger.warn("WARN: Release build falling back to debug keystore because key.properties is missing.")
                signingConfig = signingConfigs.getByName("debug")
            }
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
