"""Fail closed on the final merged Android manifest of an installable release APK."""
import json
import sys
import xml.etree.ElementTree as ET

ANDROID = "{http://schemas.android.com/apk/res/android}"
PACKAGE = "ai.tayar.adaptive"
FORBIDDEN = frozenset({
    "android.permission.SYSTEM_ALERT_WINDOW",
    "android.permission.READ_EXTERNAL_STORAGE",
    "android.permission.WRITE_EXTERNAL_STORAGE",
    "android.permission.MANAGE_EXTERNAL_STORAGE",
})

# Reviewed components from the actual signed API 36 APK. Keep the SDK callbacks
# and signature-protected receivers intact; reject newly exported components
# (including activity aliases) rather than suppressing scanner warnings.
LAUNCHER = ("activity", f"{PACKAGE}.MainActivity")
GENERIC_IDP = ("activity", "com.google.firebase.auth.internal.GenericIdpActivity")
RECAPTCHA = ("activity", "com.google.firebase.auth.internal.RecaptchaActivity")
REQUIRED_EXPORTS = frozenset({LAUNCHER, GENERIC_IDP, RECAPTCHA})
REVIEWED_EXPORTS = {
    LAUNCHER: None,
    GENERIC_IDP: None,
    RECAPTCHA: None,
    ("service", "com.google.android.gms.auth.api.signin.RevocationBoundService"):
        "com.google.android.gms.auth.api.signin.permission.REVOCATION_NOTIFICATION",
    ("receiver", "androidx.profileinstaller.ProfileInstallReceiver"): "android.permission.DUMP",
}
COMPONENTS = frozenset({"activity", "activity-alias", "service", "receiver", "provider"})
VIEW = ("android.intent.action.VIEW",)
BROWSABLE = ("android.intent.category.BROWSABLE", "android.intent.category.DEFAULT")
ACTIVITY_INTENTS = {
    LAUNCHER: {
        (("android.intent.action.MAIN",), ("android.intent.category.LAUNCHER",), ()),
        (VIEW, BROWSABLE, ((("scheme", "tayarai"),),)),
    },
    GENERIC_IDP: {(VIEW, BROWSABLE, ((("host", "firebase.auth"), ("path", "/"), ("scheme", "genericidp")),))},
    RECAPTCHA: {(VIEW, BROWSABLE, ((("host", "firebase.auth"), ("path", "/"), ("scheme", "recaptcha")),))},
}


def component_name(name):
    if not name:
        return None
    if name.startswith("."):
        return PACKAGE + name
    if "." not in name:
        return PACKAGE + "." + name
    return name


def filter_signature(intent):
    actions = tuple(sorted(node.get(ANDROID + "name", "") for node in intent.findall("action")))
    categories = tuple(sorted(node.get(ANDROID + "name", "") for node in intent.findall("category")))
    data = tuple(sorted(
        tuple(sorted((key.removeprefix(ANDROID), value) for key, value in node.attrib.items()))
        for node in intent.findall("data")
    ))
    # Unknown children can change matching semantics; require an explicit review.
    if any(node.tag not in ("action", "category", "data") for node in intent):
        raise ValueError("Unexpected element in an exported activity intent filter")
    return actions, categories, data


def verify_components(app):
    errors = []
    exported = set()
    components = set()
    if app.get(ANDROID + "taskAffinity") not in (None, ""):
        errors.append("Custom application task affinity requires security review")
    for component in app:
        if component.tag not in COMPONENTS:
            continue
        name = component_name(component.get(ANDROID + "name"))
        identity = (component.tag, name)
        if name is None or identity in components:
            errors.append("Missing or duplicate APK component name")
            continue
        components.add(identity)
        if component.get(ANDROID + "taskAffinity") not in (None, ""):
            errors.append(f"Custom task affinity requires security review: {name}")
        state = component.get(ANDROID + "exported")
        if state not in ("true", "false"):
            errors.append(f"Component export must be explicit: {name}")
        if state != "true":
            continue
        exported.add(identity)
        if identity not in REVIEWED_EXPORTS:
            errors.append(f"Unreviewed exported component: {name}")
            continue
        if component.get(ANDROID + "permission") != REVIEWED_EXPORTS[identity]:
            errors.append(f"Exported component permission differs from reviewed policy: {name}")
        if identity in ACTIVITY_INTENTS:
            filters = [filter_signature(node) for node in component.findall("intent-filter")]
            if len(filters) != len(ACTIVITY_INTENTS[identity]) or set(filters) != ACTIVITY_INTENTS[identity]:
                errors.append(f"Exported activity intent filters differ from reviewed policy: {name}")
    if missing := REQUIRED_EXPORTS - exported:
        errors.append("Required launcher/Firebase auth callback missing or not exported: " +
                      ", ".join(sorted(name for _, name in missing)))
    return errors, exported


def verify(source):
    root = ET.fromstring(source)
    if root.tag != "manifest" or root.get("package") != PACKAGE:
        raise ValueError("Unexpected APK package or manifest root")
    applications = root.findall("application")
    if len(applications) != 1:
        raise ValueError("Expected one application manifest element")
    app = applications[0]
    permissions = {
        node.get(ANDROID + "name")
        for node in root
        if node.tag in ("uses-permission", "uses-permission-sdk-23", "uses-permission-sdk-m")
    }
    errors = []
    if None in permissions or "android.permission.INTERNET" not in permissions:
        errors.append("Missing or malformed required permission declaration")
    if permissions & FORBIDDEN:
        errors.append("Forbidden permissions: " + ", ".join(sorted(permissions & FORBIDDEN)))
    if app.get(ANDROID + "allowBackup") != "false":
        errors.append("Backup must be explicitly disabled")
    if app.get(ANDROID + "usesCleartextTraffic") != "false":
        errors.append("Cleartext traffic must be explicitly disabled")
    if app.get(ANDROID + "debuggable", "false") != "false":
        errors.append("Release app must not be debuggable")
    if app.get(ANDROID + "networkSecurityConfig") is not None:
        errors.append("Separate network security configuration must be reviewed before it can override policy")
    component_errors, exported = verify_components(app)
    errors.extend(component_errors)
    if errors:
        raise ValueError("; ".join(errors))
    return {
        "status": "passed", "package": PACKAGE, "permission_count": len(permissions),
        "forbidden_permissions": [], "cleartext_disabled": True,
        "backup_disabled": True, "debuggable": False,
        "reviewed_exported_component_count": len(exported), "custom_task_affinity": False,
    }


def main():
    try:
        print(json.dumps(verify(sys.stdin.read())))
    except (ET.ParseError, ValueError) as error:
        print(f"APK manifest policy failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
