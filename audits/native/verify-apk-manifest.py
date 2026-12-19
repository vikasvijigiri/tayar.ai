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
    if errors:
        raise ValueError("; ".join(errors))
    return {
        "status": "passed", "package": PACKAGE, "permission_count": len(permissions),
        "forbidden_permissions": [], "cleartext_disabled": True,
        "backup_disabled": True, "debuggable": False,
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
