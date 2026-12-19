#!/usr/bin/env bash
# Exercise the actual Gradle init script offline, using the app's wrapper.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
wrapper="$root/mobile/android/gradlew"
test -f "$wrapper"
probe="$(mktemp -d)"
trap 'rm -rf -- "$probe"' EXIT
cat > "$probe/settings.gradle" <<'GRADLE'
pluginManagement {
    repositories {
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
rootProject.name = 'tayar-central-mirror-probe'
gradle.settingsEvaluated { settings ->
    def expected = 'https://maven-central.storage-download.googleapis.com/maven2/'
    assert settings.pluginManagement.repositories.getByName('MavenRepo').url.toString() == expected
    assert settings.pluginManagement.repositories.getByName('Gradle Central Plugin Repository').url.host == 'plugins.gradle.org'
    assert settings.dependencyResolutionManagement.repositories.getByName('MavenRepo').url.toString() == expected
}
GRADLE
cat > "$probe/build.gradle" <<'GRADLE'
buildscript {
    repositories { mavenCentral() }
}
repositories {
    mavenCentral()
    maven { name = 'AlternateCentral'; url = uri('https://repo1.maven.org/maven2/') }
    maven { name = 'ExistingGoogle'; url = uri('https://dl.google.com/dl/android/maven2/') }
    maven { name = 'Other'; url = uri('https://example.invalid/maven2/') }
}
tasks.register('verifyCentralMirror') {
    doLast {
        def expected = 'https://maven-central.storage-download.googleapis.com/maven2/'
        assert project.buildscript.repositories.getByName('MavenRepo').url.toString() == expected
        assert project.repositories.getByName('MavenRepo').url.toString() == expected
        assert project.repositories.getByName('AlternateCentral').url.toString() == expected
        assert project.repositories.getByName('ExistingGoogle').url.toString() == 'https://dl.google.com/dl/android/maven2/'
        assert project.repositories.getByName('Other').url.toString() == 'https://example.invalid/maven2/'
        println('CI Maven mirror probe passed; unrelated repositories unchanged.')
    }
}
GRADLE
bash "$wrapper" --offline --no-daemon --console=plain \
    --project-dir "$probe" --init-script "$root/audits/native/ci-central-mirror.gradle" verifyCentralMirror
