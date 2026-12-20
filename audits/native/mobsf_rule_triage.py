"""Public, version-pinned MobSF code-rule identifiers and aggregate ownership.

Rule IDs come from MobSF v4.7.1 android_rules.yaml and js_rules.yaml.
Never return scanner strings, source filenames, secret values or file contents.
"""
from collections import Counter
from pathlib import PurePosixPath

RULE_IDS = frozenset({
    "android_aar_jar_debug_enabled",
    "android_aes_ecb",
    "android_aws_ecb_default",
    "android_certificate_tamper",
    "android_certificate_transparency",
    "android_clipboard_copy",
    "android_clipboard_listen",
    "android_db_encryption",
    "android_debug_sign",
    "android_debuggable",
    "android_debugger_detect",
    "android_detect_frida",
    "android_detect_root",
    "android_dexguard_root_detection",
    "android_download_manager",
    "android_emulator_detect",
    "android_hardcoded",
    "android_hiddenui",
    "android_insecure_random",
    "android_insecure_ssl",
    "android_ip_disclosure",
    "android_jackson_deserialize",
    "android_local_server_socket",
    "android_logging",
    "android_md5",
    "android_package_tamper",
    "android_prevent_screenshot",
    "android_read_write_external",
    "android_rn_exposed_react_method",
    "android_rsa_no_oaep",
    "android_safetynet",
    "android_sha1",
    "android_sql_cipher",
    "android_sql_cipher_aes256",
    "android_sql_raw_query",
    "android_ssl_pinning",
    "android_su_detect",
    "android_tamper_detect",
    "android_tapjacking",
    "android_temp_file",
    "android_weak_ciphers",
    "android_weak_hash",
    "android_weak_iv",
    "android_webview",
    "android_webview_allow_file_from_url",
    "android_webview_debug",
    "android_webview_external",
    "android_webview_ignore_ssl",
    "android_webview_mixed_content",
    "android_world_read_write",
    "android_world_readable",
    "android_world_writable",
    "android_write_app_dir",
    "cbc_padding_oracle",
    "js_biometric_weak_fallback",
    "js_biometric_without_crypto",
    "js_cleartext_http_traffic",
    "js_client_side_auth_gate",
    "js_clipboard_sensitive_data",
    "js_console_sensitive_log",
    "js_crypto_hardcoded_key",
    "js_debug_tooling_in_release",
    "js_deeplink_open_url",
    "js_dom_xss_sink",
    "js_dynamic_code_execution",
    "js_external_storage_path",
    "js_hardcoded_secret",
    "js_insecure_async_storage",
    "js_keychain_weak_accessibility",
    "js_mmkv_without_encryption",
    "js_oauth_insecure_config",
    "js_persist_sensitive_state",
    "js_postmessage_wildcard_origin",
    "js_sqlite_injection",
    "js_tls_validation_disabled",
    "js_unencrypted_database",
    "js_weak_crypto",
    "js_webview_allow_all_navigation",
    "js_webview_debugging_enabled",
    "js_webview_dynamic_uri",
    "js_webview_file_access",
    "js_webview_inject_all_frames",
    "js_webview_javascript_enabled",
    "js_webview_mixed_content",
    "js_webview_origin_wildcard",
    "js_webview_script_injection",
    "js_webview_unverified_onmessage",
})
ORIGINS = (
    ("ai/tayar/adaptive/", "tayar_native"),
    ("com/google/firebase/", "firebase"),
    ("com/google/android/gms/", "google_play_services"),
    ("androidx/", "androidx"),
    ("com/facebook/", "react_native_meta"),
    ("expo/", "expo"),
    ("okhttp3/", "okhttp"),
    ("okio/", "okio"),
    ("kotlin/", "kotlin"),
)

def origin(path):
    if not isinstance(path, str):
        return "unknown"
    path = path.replace("\\", "/")
    parts = PurePosixPath(path).parts
    if ".." in parts:
        return "unknown"
    normalized = "/" + "/".join(parts).lstrip("/")
    for prefix, bucket in ORIGINS:
        if "/" + prefix in normalized:
            return bucket
    if normalized.endswith(".bundle") or normalized.endswith(".hbc"):
        return "bundled_js_unattributed"
    return "unattributed"

def code_rule_triage(report):
    buckets = {}
    for section in ("code_analysis", "js_analysis"):
        outer = report.get(section)
        findings = outer.get("findings") if isinstance(outer, dict) else None
        if not isinstance(findings, dict):
            buckets[section] = {"status": "unavailable"}
            continue
        result = []
        unknown = 0
        for rule_id, finding in sorted(findings.items(), key=lambda item: str(item[0])):
            if not isinstance(finding, dict):
                unknown += 1
                continue
            metadata = finding.get("metadata")
            severity = metadata.get("severity") if isinstance(metadata, dict) else None
            if severity not in ("high", "warning", "hotspot"):
                continue
            if rule_id not in RULE_IDS:
                unknown += 1
                continue
            files = finding.get("files")
            counts = Counter(origin(path) for path in files) if isinstance(files, dict) else Counter()
            result.append({"rule_id": rule_id, "severity": severity, "file_origin_counts": dict(sorted(counts.items()))})
        buckets[section] = {"status": "measured", "findings": result, "unrecognized_findings": unknown}
    return buckets
