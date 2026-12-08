import java.net.URI

plugins {
    id("com.android.application") version "9.1.0"
}

val labOrigin = providers.gradleProperty("erpLabOrigin").orElse("http://localhost:18765").get()
val labUri = URI(labOrigin)
require(labOrigin == "http://localhost:18765" || (
    labUri.scheme == "https" && labUri.host != null &&
        !labUri.host.trimEnd('.').equals("erp.example.com", ignoreCase = true) &&
        labUri.rawUserInfo == null && labUri.rawPath.isEmpty() &&
        labUri.rawQuery == null && labUri.rawFragment == null && labUri.port in -1..65535
)) { "erpLabOrigin must be an isolated HTTPS origin without a trailing slash." }

android {
    namespace = "com.example.erp"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.example.erp"
        minSdk = 26
        targetSdk = 36
        versionCode = 8
        versionName = "1.1.6"
        resValue("string", "app_title", "Knitwear ERP")
        buildConfigField("String", "SITE_ORIGIN", "\"https://erp.example.com\"")
    }

    buildTypes {
        debug {
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-lab"
            buildConfigField("String", "SITE_ORIGIN", "\"$labOrigin\"")
        }
        create("preview") {
            initWith(getByName("release"))
            applicationIdSuffix = ".preview"
            signingConfig = signingConfigs.getByName("debug")
        }
    }

    buildFeatures {
        buildConfig = true
        resValues = true
    }
}

dependencies {
    implementation("androidx.activity:activity:1.13.0")
    implementation("androidx.webkit:webkit:1.14.0")
}
