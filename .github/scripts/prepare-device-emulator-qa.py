#!/usr/bin/env python3
"""Generate a disposable, non-distributable Android device QA variant.

Never mutate the checked-in mobile source, restore production client config, or
accept an operator-supplied emulator destination. The only allowed endpoints
are the Android emulator's alias of the CI host loopback and a demo project.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile
from urllib.request import ProxyHandler, build_opener
from pathlib import Path

PROJECT = "demo-tayar-device"
PACKAGE = "ai.tayar.adaptive.qa"
HOST = "10.0.2.2"
AUTH_URL = f"http://{HOST}:9099"
API_URL = f"http://{HOST}:8001"
ANDROID = "{http://schemas.android.com/apk/res/android}"
RESOURCE = "qa_device_network_security"

NETWORK_XML = """<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false" />
    <domain-config cleartextTrafficPermitted="true">
        <domain includeSubdomains="false">10.0.2.2</domain>
    </domain-config>
</network-security-config>
"""


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def make_variant(source: Path, target: Path) -> None:
    source, target = source.resolve(), target.resolve()
    if target.exists() or target.is_relative_to(source.parent):
        raise ValueError("QA must use a new directory outside the checked-in repository")
    config = json.loads((source / "app.json").read_text(encoding="utf-8"))
    expo = config["expo"]
    android = expo["android"]
    build_props = next(p[1]["android"] for p in expo["plugins"]
                       if isinstance(p, list) and p[0] == "expo-build-properties")
    if android["package"] != "ai.tayar.adaptive" or android.get("allowBackup") is not False or build_props.get("usesCleartextTraffic") is not False:
        raise ValueError("Production Android security policy is not intact")
    # Do not copy ignored files, local configuration, build products or secrets.
    shutil.copytree(source, target, ignore=shutil.ignore_patterns(
        "node_modules", "android", "ios", ".expo", ".git", ".gitignore",
        "google-services.json", "GoogleService-Info.plist", ".env*", "*.keystore",
        "*.p12", "*.jks", "*.apk", "*.aab", ".test-build"))
    expo.update(name="Tayar.ai Emulator QA", scheme="tayardeviceqa")
    android["package"] = PACKAGE
    write_json(target / "app.json", config)
    write_json(target / "google-services.json", {
        "project_info": {"project_number": "123456789012", "project_id": PROJECT,
                         "storage_bucket": f"{PROJECT}.appspot.com"},
        "client": [{"client_info": {"mobilesdk_app_id": "1:123456789012:android:0123456789abcdef012345",
                                    "android_client_info": {"package_name": PACKAGE}},
                    "oauth_client": [],
                    "api_key": [{"current_key": "AIzaSy000000000000000000000000000000000"}],
                    "services": {"appinvite_service": {"other_platform_oauth_client": []}}}],
        "configuration_version": "1",
    })
    app_path = target / "App.tsx"
    original = app_path.read_text(encoding="utf-8")
    # Eliminate production fallbacks entirely in this variant, rather than
    # depending on environment-variable substitution in a minified bundle.
    updated, count = re.subn(r"^const API_BASE_URL = .*;$", f'const API_BASE_URL = "{API_URL}";', original, flags=re.MULTILINE)
    # Require every HTTP(S) literal in the generated application entry point
    # to be the exact fixed emulator API URL. A substring deny-list is not an
    # origin validator and cannot guarantee isolation if another URL is added.
    urls = re.findall(r"""https?://[^\s"'`]+""", updated, flags=re.IGNORECASE)
    if count != 1 or urls != [API_URL]:
        raise ValueError("Unexpected API endpoint layout; QA variant not safe")
    app_path.write_text(updated, encoding="utf-8")

    firebase_path = target / "src/auth/firebase.ts"
    original = firebase_path.read_text(encoding="utf-8")
    # In the QA copy only, connect the real Firebase native SDK before any
    # session listener, token read or phone sign-in. The SDK instance still
    # owns session persistence and native confirmation exactly as production.
    if original.count("auth()") < 5:
        raise ValueError("Unexpected Firebase auth access layout")
    source_text = original.replace("auth()", "deviceQaAuth()")
    # No real Google OAuth client remains in the disposable source; both
    # Google-provider entry points fail before an external sign-in operation.
    source_text = re.sub(r"[0-9]+-[A-Za-z0-9_-]+\.apps\.googleusercontent\.com", "000000000000-device-emulator.invalid.apps.googleusercontent.com", source_text)
    anchor = "import { GoogleSignin } from \"@react-native-google-signin/google-signin\";"
    if source_text.count(anchor) != 1:
        raise ValueError("Unexpected native Google client import")
    helper = f'''
let deviceQaConfigured = false;
function deviceQaAuth(): FirebaseAuthTypes.Module {{
  const instance = auth();
  if (instance.app.options.projectId !== "{PROJECT}") throw new Error("Unexpected emulator project");
  if (!deviceQaConfigured) {{
    instance.useEmulator("{AUTH_URL}");
    instance.settings.appVerificationDisabledForTesting = true;
    deviceQaConfigured = true;
  }}
  return instance;
}}
'''
    source_text = source_text.replace(anchor, anchor + "\n" + helper)
    for name in ("signInWithGoogle", "reauthenticateGoogle"):
        pattern = rf"^(export async function {name}\([^\n]*\)\s*:\s*Promise<[^\n]+>\s*\{{)"
        source_text, count = re.subn(pattern, r'\1\n  if (deviceQaAuth().app.options.projectId === "demo-tayar-device") throw new Error("Google is disabled in device emulator QA");', source_text, flags=re.MULTILINE)
        if count != 1:
            raise ValueError(f"Could not disable {name} in emulator-only variant")
    # Cloud configuration may live in a build-specific helper. Never leave a
    # production OAuth ID in this copy even when Metro includes unused modules.
    google_helper = firebase_path.with_name("googleClient.ts")
    if google_helper.exists():
        google_helper.write_text(re.sub(
            r"[0-9]+-[A-Za-z0-9_-]+\.apps\.googleusercontent\.com",
            "000000000000-device-emulator.invalid.apps.googleusercontent.com",
            google_helper.read_text(encoding="utf-8"),
        ).replace("1019590571254", "000000000000"), encoding="utf-8")
    source_text, count = re.subn(
        r"^export function configureFirebaseAuth\(\): void \{.*?^\}",
        "export function configureFirebaseAuth(): void { deviceQaAuth(); }",
        source_text, flags=re.MULTILINE | re.DOTALL,
    )
    if count != 1:
        raise ValueError("Cannot isolate Google configuration")
    # Sign-out still clears the Firebase native session; do not call Google's
    # native provider in this device test (the AOSP image has no Play Services).
    source_text, count = re.subn(
        r"^  await GoogleSignin.signOut\(\).catch\(\(\) => undefined\);\n",
        "", source_text, flags=re.MULTILINE,
    )
    if count != 1:
        raise ValueError("Cannot isolate external provider sign-out")
    firebase_path.write_text(source_text, encoding="utf-8")


def configure_generated_manifest(target: Path) -> None:
    config = json.loads((target / "app.json").read_text(encoding="utf-8"))
    services = json.loads((target / "google-services.json").read_text(encoding="utf-8"))
    if config["expo"]["android"]["package"] != PACKAGE or services["project_info"]["project_id"] != PROJECT:
        raise ValueError("Refusing network policy change outside the synthetic QA package")
    manifest = target / "android/app/src/main/AndroidManifest.xml"
    text = manifest.read_text(encoding="utf-8")
    node = ET.fromstring(text).find("application")
    if node is None or node.get(ANDROID + "networkSecurityConfig") is not None:
        raise ValueError("Unexpected generated Android network security policy")
    if node.get(ANDROID + "usesCleartextTraffic", "false") != "false":
        raise ValueError("QA must never allow general-purpose cleartext traffic")
    # Preserve Expo manifest namespace declarations and comments. The XML
    # parser validates our exact targeted edit afterward.
    text, count = re.subn(r"<application(?=\s)", f'<application android:networkSecurityConfig="@xml/{RESOURCE}"', text)
    if count != 1:
        raise ValueError("Expected one Android application element")
    result = ET.fromstring(text).find("application")
    if result is None or result.get(ANDROID + "networkSecurityConfig") != f"@xml/{RESOURCE}":
        raise ValueError("Network policy was not installed")
    manifest.write_text(text, encoding="utf-8")
    # Release source-set overlay makes the QA-only manifest policy explicit
    # even if a dependency or Expo's generated main manifest changes.
    release_manifest = target / "android/app/src/release/AndroidManifest.xml"
    release_manifest.parent.mkdir(parents=True, exist_ok=True)
    if release_manifest.exists():
        raise ValueError("Unexpected existing release manifest overlay; review before changing it")
    release_manifest.write_text(
        '<manifest xmlns:android="http://schemas.android.com/apk/res/android" '
        'xmlns:tools="http://schemas.android.com/tools"><application '
        'android:networkSecurityConfig="@xml/qa_device_network_security" '
        'tools:replace="android:networkSecurityConfig"/></manifest>\n',
        encoding="utf-8",
    )
    resources = target / "android/app/src/main/res/xml"
    resources.mkdir(parents=True, exist_ok=True)
    (resources / f"{RESOURCE}.xml").write_text(NETWORK_XML, encoding="utf-8")


def validate_packaged_manifest(manifest_xml: str, resource_dump: str) -> None:
    root = ET.fromstring(manifest_xml)
    app = root.find("application")
    if root.get("package") != PACKAGE or app is None:
        raise ValueError("Packaged QA application identity is invalid")
    if app.get(ANDROID + "allowBackup") != "false" or app.get(ANDROID + "debuggable", "false") != "false":
        raise ValueError("Packaged QA backup or debug policy is invalid")
    if app.get(ANDROID + "usesCleartextTraffic", "false") != "false":
        raise ValueError("Packaged QA cleartext policy is invalid")
    # Resolve numeric, qualified, or named references against the actual APK
    # resource table; do not accept arbitrary resource IDs.
    ids = re.findall(
        r"(?m)^\s*resource\s+(0x[0-9a-fA-F]+)\s+(?:" + re.escape(PACKAGE) + r":)?xml/" + RESOURCE + r"(?:\s|$)",
        resource_dump,
    )
    if len(set(ids)) != 1:
        raise ValueError("Packaged QA network policy resource is missing or ambiguous")
    reference = app.get(ANDROID + "networkSecurityConfig", "")
    allowed = {"@xml/" + RESOURCE, "@" + PACKAGE + ":xml/" + RESOURCE,
               "@" + ids[0], "@ref/" + ids[0], "@" + str(int(ids[0], 16))}
    if reference not in allowed:
        raise ValueError("Packaged QA manifest does not reference its exact isolated network policy")
    denied = {"android.permission." + name for name in
              ("SYSTEM_ALERT_WINDOW", "READ_EXTERNAL_STORAGE", "WRITE_EXTERNAL_STORAGE", "MANAGE_EXTERNAL_STORAGE")}
    if any(node.get(ANDROID + "name") in denied for node in root
           if node.tag in {"uses-permission", "uses-permission-sdk-23", "uses-permission-sdk-m"}):
        raise ValueError("Packaged QA manifest declares forbidden permission")


def packaged_network_resource_path(resource_dump: str, apk: Path) -> str:
    """Resolve the exact resource-table file, including AAPT2 shortened paths."""
    header = re.compile(r"(?m)^\s*resource\s+0x[0-9a-fA-F]+\s+(?:"
                        + re.escape(PACKAGE) + r":)?xml/" + RESOURCE + r"(?:\s|$)")
    matches = list(header.finditer(resource_dump))
    if len(matches) != 1:
        raise ValueError("Packaged QA network policy resource is missing or ambiguous")
    # Bound extraction to this resource entry; a following XML resource is
    # never an acceptable fallback. Every configuration must refer to the
    # same file so Android cannot select an unchecked alternative.
    rest = resource_dump[matches[0].end():]
    block = re.split(r"(?m)^\s*resource\s+0x[0-9a-fA-F]+\s+", rest, maxsplit=1)[0]
    paths = re.findall(r"\(file\)\s+(\S+)", block)
    if len(paths) != 1:
        raise ValueError("Expected exactly one packaged network-policy XML file")
    path = paths[0]
    if not re.fullmatch(r"res/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*\.xml", path):
        raise ValueError("Unsafe packaged network-policy resource path")
    if any(part in {".", ".."} for part in path.split("/")):
        raise ValueError("Unsafe packaged network-policy resource path")
    with zipfile.ZipFile(apk) as archive:
        if archive.namelist().count(path) != 1 or archive.getinfo(path).file_size == 0:
            raise ValueError("Network-policy XML missing or ambiguous in packaged APK")
    return path


def validate_packaged_network_xml(decoded_xml: str, xmltree: str) -> None:
    """Check shape/attributes and exact domain text independently.

    apkanalyzer may omit binary XML text nodes when printing XML. AAPT2's
    xmltree visitor prints text as T: '...'. Never assume the domain from
    the source file or merely accept absence in decoded XML.
    """
    root = ET.fromstring(decoded_xml)
    if root.tag != "network-security-config" or root.attrib or len(root) != 2:
        raise ValueError("Unexpected packaged network policy shape")
    base, config = root
    if (base.tag != "base-config" or base.attrib != {"cleartextTrafficPermitted": "false"}
            or len(base) != 0 or config.tag != "domain-config"
            or config.attrib != {"cleartextTrafficPermitted": "true"} or len(config) != 1):
        raise ValueError("Unexpected packaged network policy settings")
    domain = config[0]
    if domain.tag != "domain" or domain.attrib != {"includeSubdomains": "false"} or len(domain):
        raise ValueError("Unexpected packaged domain policy")
    if domain.text is not None and domain.text.strip() != HOST:
        raise ValueError("Decoded XML contains an unexpected domain")
    for node in (root, base, config):
        if node.text and node.text.strip():
            raise ValueError("Unexpected network policy text")
    if any(node.tail and node.tail.strip() for node in (root, base, config, domain)):
        raise ValueError("Unexpected network policy text")

    elements = []
    stack = []
    text_nodes = []
    for line in xmltree.splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"( *)E: ([a-z-]+) \(line=[0-9]+\)", line)
        if match:
            indent, name = len(match[1]), match[2]
            while stack and indent <= stack[-1][0]:
                stack.pop()
            stack.append((indent, name))
            elements.append(tuple(name for _, name in stack))
            continue
        attr = re.fullmatch(r"( *)A: .+", line)
        if attr:
            if not stack or len(attr[1]) <= stack[-1][0]:
                raise ValueError("Unexpected AAPT2 XML attribute placement")
            continue
        value = re.fullmatch(r"( *)T: '([^']*)'", line)
        if value:
            indent = len(value[1])
            while stack and indent <= stack[-1][0]:
                stack.pop()
            if not stack:
                raise ValueError("Unexpected AAPT2 XML text placement")
            if value[2].strip():
                text_nodes.append((tuple(name for _, name in stack), value[2]))
            continue
        raise ValueError("Unexpected AAPT2 XML tree record")
    desired = [
        ("network-security-config",),
        ("network-security-config", "base-config"),
        ("network-security-config", "domain-config"),
        ("network-security-config", "domain-config", "domain"),
    ]
    if elements != desired or text_nodes != [(desired[-1], HOST)]:
        raise ValueError("Compiled XML does not contain the single exact emulator-only domain")


def split_flow(source: Path, output: Path) -> None:
    text = source.read_text(encoding="utf-8")
    if text.count("appId: ai.tayar.adaptive\n") != 1:
        raise ValueError("Expected the production journey source")
    text = text.replace("appId: ai.tayar.adaptive\n", f"appId: {PACKAGE}\n")
    marker = '- tapOn:\n    id: "auth-otp"\n'
    if text.count(marker) != 1 or "${TEST_PHONE}" not in text or "${TEST_OTP}" not in text:
        raise ValueError("Expected one OTP boundary in the authenticated journey")
    request, continuation = text.split(marker, 1)
    # Only the exact process restart preserving native app data is allowed.
    # The source flow asserts the restored session and the post-logout state.
    restarts = "- launchApp:\n    clearState: false\n    stopApp: true\n"
    remaining = continuation.replace(restarts, "")
    if ("${TEST_OTP}" in request or "launchApp" in remaining
            or "clearState" in remaining or "${TEST_PHONE}" in continuation):
        raise ValueError("Unexpected credential or app state reset in split journey")
    output.mkdir(parents=True, exist_ok=False)
    (output / "request-otp.yaml").write_text(request, encoding="utf-8")
    (output / "verify-and-navigate.yaml").write_text(f"appId: {PACKAGE}\n---\n" + marker + continuation, encoding="utf-8")


# Only fixed labels from the checked-in journey can leave this isolated runner.
# Never copy a Maestro command, unknown error, input, or raw log into evidence.
JOURNEY_LABELS = (
    ("auth-otp", "otp_entry"),
    ("^Verify$", "otp_verification"),
    ("Your learning dashboard", "dashboard"),
    ("today-design-02", "dashboard"),
    ("^Learn$", "learn_navigation"),
    ("Choose your exam", "exam_catalog"),
    ("Learn & Prepare", "exam_catalog"),
    ("^SSC$", "ssc_filter"),
    ("View SSC CGL course details", "ssc_course"),
    ("^RRB$", "rrb_filter"),
    ("View RRB NTPC course details", "rrb_course"),
    ("Course overview", "course_overview"),
    ("Start verified practice", "practice_start"),
    ("Practice / Quiz", "practice_screen"),
    ("SOURCE-VERIFIED CONTENT", "verified_question"),
    ("Answer option A", "answer_selection"),
    ("Submit answer", "answer_submission"),
    ("Step-by-step explanation", "answer_feedback"),
    ("Restart set", "restart_set"),
    ("practice-restart-footer", "restart_trigger"),
    ("Start a new set", "restart_title"),
    ("Start new set", "restart_confirm_button"),
    ("practice-restart-title", "restart_title"),
    ("practice-restart-confirm", "restart_confirm_button"),
    ("^Cancel$", "restart_cancel"),
    ("practice-restart-cancel", "restart_cancel"),
    ("^Progress$", "progress_navigation"),
    ("Your Progress", "progress_screen"),
    ("Your revision plan", "revision_navigation"),
    ("Revision & saved practice", "revision_screen"),
    ("^Profile$", "profile_navigation"),
    ("My Profile", "profile_screen"),
    ("View membership", "membership_navigation"),
    ("Upgrade to Tayar Pro", "membership_screen"),
    ("Purchases unavailable", "payments_disabled"),
    ("Back to profile", "profile_return"),
    ("Sign out securely", "sign_out"),
    ("auth-phone", "signed_out"),
    ("Continue with Google", "sign_in_screen"),
)


def diagnose_journey(log: str) -> dict:
    """Produce allow-listed observations; not a diagnosis of app correctness."""
    results = {"last_reported_completed": "unknown", "reported_failure": "unknown"}
    for raw in log.splitlines():
        line = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", raw)
        # Match a fixed selector only, not arbitrary private text or values.
        candidates = {stage for label, stage in JOURNEY_LABELS
                      if label.casefold() in line.casefold()}
        if len(candidates) != 1:
            continue
        stage = next(iter(candidates))
        if re.search(r"\bFAILED\b", line, re.I):
            results["reported_failure"] = stage
        elif re.search(r"\bCOMPLETED\b|\bSUCCESS\b|\bPASSED\b", line, re.I):
            results["last_reported_completed"] = stage
    return results


def get_otp(data: dict) -> str:
    entries = data.get("verificationCodes")
    if not isinstance(entries, list):
        raise ValueError("Unexpected local emulator verification-code response")
    # Fail closed unless only the one known synthetic phone exists.
    if len(entries) != 1 or entries[0].get("phoneNumber") != "+916000000000":
        raise ValueError("Expected exactly one verification session for the synthetic phone")
    code = entries[0].get("code")
    if not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code):
        raise ValueError("Local emulator did not provide a six-digit SMS simulation code")
    return code


def retrieve_otp() -> str:
    opener = build_opener(ProxyHandler({}))
    with opener.open(f"http://127.0.0.1:9099/emulator/v1/projects/{PROJECT}/verificationCodes", timeout=5) as response:
        return get_otp(json.load(response))


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("variant")
    build.add_argument("source", type=Path)
    build.add_argument("target", type=Path)
    manifest = sub.add_parser("manifest")
    manifest.add_argument("target", type=Path)
    packaged = sub.add_parser("verify-packaged-manifest")
    packaged.add_argument("manifest", type=Path)
    packaged.add_argument("resource_dump", type=Path)
    resource_path = sub.add_parser("network-resource-path")
    resource_path.add_argument("resource_dump", type=Path)
    resource_path.add_argument("apk", type=Path)
    network_xml = sub.add_parser("verify-network-xml")
    network_xml.add_argument("decoded_xml", type=Path)
    network_xml.add_argument("xmltree", type=Path)
    flow = sub.add_parser("split-flow")
    flow.add_argument("source", type=Path)
    flow.add_argument("output", type=Path)
    diagnosis = sub.add_parser("diagnose-journey")
    diagnosis.add_argument("log", type=Path)
    diagnosis.add_argument("output", type=Path)
    sub.add_parser("otp")
    args = parser.parse_args()
    match args.command:
        case "variant": make_variant(args.source, args.target)
        case "manifest": configure_generated_manifest(args.target)
        case "verify-packaged-manifest": validate_packaged_manifest(args.manifest.read_text(), args.resource_dump.read_text())
        case "network-resource-path": print(packaged_network_resource_path(args.resource_dump.read_text(), args.apk))
        case "verify-network-xml": validate_packaged_network_xml(args.decoded_xml.read_text(), args.xmltree.read_text())
        case "split-flow": split_flow(args.source, args.output)
        case "diagnose-journey":
            raw = args.log.read_text(encoding="utf-8", errors="replace")
            args.output.write_text(json.dumps(diagnose_journey(raw), indent=2) + "\n", encoding="utf-8")
        case "otp": print(retrieve_otp())


if __name__ == "__main__":
    main()
