"""Verify a downloaded production APK against trusted source and signing policy.

Run only against the artifact from a successful, main-only production dispatch.
No private signing material is needed. Do not treat this as device/auth acceptance.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

from verify_production_certificate import verify as verify_certificate

PACKAGE = "ai.tayar.adaptive"
APK_NAME = "app-release.apk"
CHECKSUM_PATH = "android/app/build/outputs/apk/release/app-release.apk"
BUILD_FIELDS = {"app_name", "app_version", "package_id", "commit", "signing_persistent", "sha256"}
MAX_APK_BYTES = 100 * 1024 * 1024


def sha256(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def unique_file(root, name):
    matches = list(root.rglob(name))
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {name}")
    path = matches[0]
    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Unsafe artifact file: {name}")
    return path


def read_build_info(path):
    if path.stat().st_size > 4096:
        raise ValueError("Build info exceeds limit")
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if not separator or key not in BUILD_FIELDS or key in result or not value:
            raise ValueError("Malformed or duplicate build metadata")
        result[key] = value
    if set(result) != BUILD_FIELDS:
        raise ValueError("Incomplete build metadata")
    return result


def verify_provenance(root, expected_commit, expected_version):
    if not re.fullmatch(r"[0-9a-f]{40}", expected_commit):
        raise ValueError("Expected full lowercase main commit SHA")
    root = Path(root)
    apk = unique_file(root, APK_NAME)
    build_info = unique_file(root, "android-apk-build-info.txt")
    checksum = unique_file(root, "android-apk-sha256.txt")
    fields = read_build_info(build_info)
    if fields["app_name"] != "Tayar.ai" or fields["package_id"] != PACKAGE:
        raise ValueError("Build metadata app/package mismatch")
    if fields["commit"] != expected_commit or fields["app_version"] != expected_version:
        raise ValueError("Build metadata commit/version mismatch")
    if fields["signing_persistent"] != "true":
        raise ValueError("Artifact is not explicitly persistently signed")
    if checksum.stat().st_size > 512:
        raise ValueError("Checksum manifest exceeds limit")
    checksum_text = checksum.read_text(encoding="utf-8")
    match = re.fullmatch(r"([0-9a-f]{64})  " + re.escape(CHECKSUM_PATH) + r"\n?", checksum_text)
    if not match:
        raise ValueError("Malformed APK checksum manifest")
    size = apk.stat().st_size
    if not 0 < size <= MAX_APK_BYTES:
        raise ValueError("APK size is outside product limit")
    digest = sha256(apk)
    if digest != fields["sha256"] or digest != match.group(1):
        raise ValueError("APK digest does not match both provenance records")
    return apk, fields, digest, size


def verify_android_tools(apk, expected_cert, expected_version, expected_code, apksigner, aapt):
    signatures = subprocess.run(
        [apksigner, "verify", "--verbose", "--print-certs", str(apk)],
        check=True, capture_output=True, text=True, timeout=90,
    )
    verify_certificate(signatures.stdout, expected_cert)
    badging = subprocess.run(
        [aapt, "dump", "badging", str(apk)], check=True, capture_output=True, text=True, timeout=90,
    )
    package_lines = [line for line in badging.stdout.splitlines() if line.startswith("package: ")]
    if len(package_lines) != 1:
        raise ValueError("Expected one package identity from aapt")
    identity = re.fullmatch(
        r"package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'(?: .*)?",
        package_lines[0],
    )
    if not identity or identity.groups() != (PACKAGE, str(expected_code), expected_version):
        raise ValueError("APK package/versionCode/versionName does not match trusted source")


def verify_artifact(root, app_config, expected_commit, expected_cert, apksigner, aapt, stage, evidence):
    config = json.loads(Path(app_config).read_text(encoding="utf-8"))["expo"]
    if config["name"] != "Tayar.ai" or config["android"]["package"] != PACKAGE:
        raise ValueError("Trusted app configuration identity mismatch")
    version = config["version"]
    code = config["android"]["versionCode"]
    if not isinstance(version, str) or not version or type(code) is not int or code <= 0:
        raise ValueError("Invalid trusted app version")
    apk, fields, digest, size = verify_provenance(root, expected_commit, version)
    verify_android_tools(apk, expected_cert, version, code, apksigner, aapt)
    stage = Path(stage)
    evidence = Path(evidence)
    # Stage the exact verified bytes at a fresh path for the device job.
    with apk.open("rb") as source, stage.open("xb") as target:
        shutil.copyfileobj(source, target)
    if sha256(stage) != digest:
        raise ValueError("Staged APK digest mismatch")
    result = {
        "schema_version": 1,
        "commit": expected_commit,
        "package_id": fields["package_id"],
        "app_version": version,
        "android_version_code": code,
        "apk_sha256": digest,
        "apk_bytes": size,
        "signing_persistent": True,
        "certificate_sha256": expected_cert.lower(),
        "artifact_verification": "passed",
        "device_acceptance": "not_run",
        "upgrade_acceptance": "not_run",
        "hosted_auth_acceptance": "not_run",
    }
    with evidence.open("x", encoding="utf-8") as file:
        json.dump(result, file, indent=2)
        file.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("artifact", "app-config", "expected-commit", "expected-certificate",
                     "apksigner", "aapt", "stage-apk", "evidence"):
        parser.add_argument("--" + argument, required=True)
    args = parser.parse_args()
    try:
        verify_artifact(
            args.artifact, args.app_config, args.expected_commit, args.expected_certificate,
            args.apksigner, args.aapt, args.stage_apk, args.evidence,
        )
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        # Never print raw APK manifest or its native tool output.
        if isinstance(exc, subprocess.SubprocessError):
            parser.exit(1, "Production APK native verification failed.\n")
        parser.exit(1, f"Production APK verification failed: {exc}\n")
    print("Production APK provenance, signing, identity and staged-byte verification passed.")


if __name__ == "__main__":
    main()
