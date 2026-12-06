plugins {
    id("com.android.application")
}

android {
    namespace = "com.c6h5gp.pindou"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.c6h5gp.pindou"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "1.2.0-android"
    }

    buildTypes {
        debug {
            isMinifyEnabled = false
        }
        release {
            isMinifyEnabled = false
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildToolsVersion = "35.0.0"
}
