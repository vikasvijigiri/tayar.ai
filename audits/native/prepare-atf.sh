#!/usr/bin/env bash
# Apply only to the CI-generated native project, never to the shipped app source.
set -Eeuo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
module="$root/mobile/android/app"
test -f "$module/build.gradle"
if ! grep -q 'Tayar CI Android ATF instrumentation' "$module/build.gradle"; then
  cat >> "$module/build.gradle" <<'GRADLE'

// Tayar CI Android ATF instrumentation
android {
    testBuildType "release"
    defaultConfig {
        testInstrumentationRunner "androidx.test.runner.AndroidJUnitRunner"
    }
}

// Restrict the alternate Maven Central endpoint to the failing JUnit group.
// Do not broaden repository trust to arbitrary mirrors.
repositories {
    exclusiveContent {
        forRepository {
            maven {
                name = "TayarJUnitCentral"
                url = uri("https://repo1.maven.org/maven2/")
            }
        }
        filter {
            includeModule("junit", "junit")
        }
    }
}

dependencies {
    androidTestImplementation "androidx.test:runner:1.6.2"
    androidTestImplementation "androidx.test.ext:junit:1.2.1"
    androidTestImplementation "androidx.test.espresso:espresso-core:3.6.1"
    androidTestImplementation "androidx.test.espresso:espresso-accessibility:3.6.1"
    androidTestImplementation "androidx.test.uiautomator:uiautomator:2.3.0"
}
GRADLE
fi
destination="$module/src/androidTest/java/ai/tayar/adaptive/audit"
mkdir -p "$destination"
cp "$root/audits/native/atf/LoginAccessibilityTest.java" "$destination/"
