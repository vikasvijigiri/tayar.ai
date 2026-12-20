"""Fail closed unless apksigner reports the single approved certificate."""
import re
import sys

FINGERPRINT = re.compile(r"(?:[0-9a-f]{64}|(?:[0-9a-f]{2}:){31}[0-9a-f]{2})", re.I)
LABEL = re.compile(
    r"^\s*(?:V[123](?:\.\d+)?\s+)?Signer(?:\s*#\d+)?\s*:?\s+"
    r"certificate\s+SHA[- ]?256(?:\s+(?:digest|fingerprint))?\s*:\s*(.*?)\s*$",
    re.I,
)

def verify(report, expected):
    if not re.fullmatch(r"[0-9a-f]{64}", expected, re.I):
        raise ValueError("Missing or invalid approved certificate fingerprint")
    matches = [m.group(1) for line in report.splitlines() if (m := LABEL.fullmatch(line))]
    if len(matches) != 1 or not FINGERPRINT.fullmatch(matches[0]):
        raise ValueError("Expected exactly one valid APK signer certificate fingerprint")
    if matches[0].replace(":", "").lower() != expected.lower():
        raise ValueError("Release certificate fingerprint mismatch")

if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("Expected approved SHA-256 fingerprint argument")
        verify(sys.stdin.read(), sys.argv[1])
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
    print("APK signer matches approved production certificate.")
