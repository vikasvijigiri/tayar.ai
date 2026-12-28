"""Verify a real in-place update on the disposable production CI emulator."""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

PACKAGE = "ai.tayar.adaptive"


def validate(apk, evidence, old_apk, old_evidence):
    new = json.loads(evidence.read_text())
    old = json.loads(old_evidence.read_text())
    for binary, report in ((apk, new), (old_apk, old)):
        with binary.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if (report.get("artifact_verification") != "passed"
                or report.get("signing_persistent") is not True
                or report.get("package_id") != PACKAGE
                or report.get("apk_sha256") != digest
                or not re.fullmatch(r"[a-f0-9]{64}", report.get("certificate_sha256", ""))
                or not re.fullmatch(r"[a-f0-9]{40}", report.get("commit", ""))
                or type(report.get("android_version_code")) is not int):
            raise ValueError("Unverified production APK evidence")
    if (new["certificate_sha256"] != old["certificate_sha256"]
            or new["commit"] == old["commit"]
            or old["android_version_code"] <= 0
            or new["android_version_code"] <= old["android_version_code"]):
        raise ValueError("Release signing or strictly increasing version code mismatch")
    if (new.get("device_acceptance") != "fresh_install_launch_relaunch_passed"
            or new.get("upgrade_acceptance") != "not_run"
            or new.get("device") != {"kind": "hosted_emulator", "api_level": 35, "abi": "x86_64"}):
        raise ValueError("Fresh hosted-emulator acceptance is required first")
    return new, old


def adb(*args):
    return subprocess.run(["adb", *map(str, args)], check=True, capture_output=True,
                          text=True, timeout=180).stdout.strip()


def install(*args):
    if adb(*args) != "Success":
        raise ValueError("Android package manager did not report success")


def installed_details():
    out = adb("shell", "dumpsys", "package", PACKAGE)
    code = re.search(r"(?m)^\s*versionCode=(\d+)", out)
    timestamp = re.search(r"(?m)^\s*firstInstallTime=(.+)$", out)
    if not code or not timestamp:
        raise ValueError("Installed package metadata missing")
    return int(code.group(1)), timestamp.group(1).strip()


def launch():
    adb("shell", "monkey", "-p", PACKAGE, "1")
    for _ in range(10):
        try:
            if adb("shell", "pidof", PACKAGE):
                time.sleep(5)
                if adb("shell", "pidof", PACKAGE):
                    return
        except subprocess.CalledProcessError:
            pass
        time.sleep(3)
    raise ValueError("Application process did not remain alive")


def run(apk, evidence, old_apk, old_evidence):
    new, old = validate(apk, evidence, old_apk, old_evidence)
    if (adb("shell", "getprop", "ro.kernel.qemu") != "1"
            or adb("shell", "getprop", "ro.build.version.sdk") != "35"
            or adb("shell", "getprop", "ro.product.cpu.abi") != "x86_64"
            or os.environ.get("GITHUB_ACTIONS") != "true"):
        raise ValueError("Refusing reset outside disposable hosted CI emulator")
    if installed_details()[0] != new["android_version_code"]:
        raise ValueError("Fresh candidate not installed")
    # Reset only this disposable CI emulator to arrange the previous release.
    install("uninstall", PACKAGE)
    install("install", old_apk)
    old_code, first_installed = installed_details()
    if old_code != old["android_version_code"]:
        raise ValueError("Wrong prior APK installed")
    launch()
    adb("shell", "am", "force-stop", PACKAGE)
    # Do not uninstall, clear data or allow downgrades during the actual upgrade.
    install("install", "-r", apk)
    new_code, updated_first_installed = installed_details()
    if new_code != new["android_version_code"] or updated_first_installed != first_installed:
        raise ValueError("Upgrade did not retain original installed package identity")
    launch()
    adb("shell", "am", "force-stop", PACKAGE)
    launch()
    new["upgrade_acceptance"] = "in_place_install_launch_relaunch_passed"
    new["upgrade_from"] = {"commit": old["commit"], "android_version_code": old_code,
                           "apk_sha256": old["apk_sha256"]}
    evidence.write_text(json.dumps(new, indent=2) + "\n")
    print("Signed in-place upgrade passed; original installation timestamp preserved.")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
