"""Generate and verify the Linux CPython 3.12 CI dependency locks."""

import argparse
import email
import hashlib
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIRECT = re.compile(r"(?P<name>[\w.-]+)(?P<extras>\[[\w.,-]+\])?==(?P<version>[^\s]+)", re.ASCII)
LOCKED = re.compile(DIRECT.pattern + r" --hash=sha256:(?P<digest>[a-f0-9]{64})", re.ASCII)
HEADER = """# CPython 3.12, Linux x86_64, binary wheels only.
# Generated from resolved upstream wheels; direct and transitive dependencies are pinned.
# Refresh as documented in backend/DEPENDENCY_LOCKS.md; do not edit hashes manually.
"""


def canonical(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def direct_requirements(path, stack=()):
    path = path.resolve()
    if path in stack:
        raise ValueError(f"Recursive requirements include: {path}")
    result = {}
    for number, raw in enumerate(path.read_text().splitlines(), 1):
        line = raw.partition("#")[0].strip()
        if not line:
            continue
        if line.startswith("-r "):
            entries = direct_requirements(path.parent / line[3:].strip(), stack + (path,))
        else:
            match = DIRECT.fullmatch(line)
            if not match:
                raise ValueError(f"{path}:{number}: expected an exact direct dependency pin")
            entries = {canonical(match["name"]): (match["version"], match["extras"] or "")}
        for name, pin in entries.items():
            if name in result and result[name] != pin:
                raise ValueError(f"Conflicting direct pins: {name}")
            result[name] = pin
    return result


def locked_requirements(path):
    result = {}
    for number, raw in enumerate(path.read_text().splitlines(), 1):
        line = raw.partition("#")[0].strip()
        if not line:
            continue
        match = LOCKED.fullmatch(line)
        if not match:
            raise ValueError(f"{path}:{number}: expected an exact pin with one SHA256 hash")
        name = canonical(match["name"])
        if name in result:
            raise ValueError(f"{path}:{number}: duplicate dependency {name}")
        result[name] = (match["version"], match["extras"] or "", match["digest"])
    if not result:
        raise ValueError(f"Empty dependency lock: {path}")
    return result


def verify_direct(direct, locked):
    for name, pin in direct.items():
        if locked.get(name, ())[:2] != pin:
            raise ValueError(f"Lock is missing or differs from direct pin: {name}{pin[1]}=={pin[0]}")


def verify_subset(base, extended, label):
    for name, pin in base.items():
        if extended.get(name) != pin:
            raise ValueError(f"{label} resolved wheel mismatch: {name}")


def generate(wheels, requirements, output):
    direct = direct_requirements(requirements)
    result = {}
    for wheel in sorted(wheels.glob("*.whl")):
        with zipfile.ZipFile(wheel) as archive:
            [metadata] = [name for name in archive.namelist() if name.endswith(".dist-info/METADATA")]
            message = email.message_from_bytes(archive.read(metadata))
        name = canonical(message["Name"])
        version = message["Version"]
        if name in result:
            raise ValueError(f"Duplicate resolved wheel: {name}")
        with wheel.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        result[name] = (version, direct.get(name, ("", ""))[1], digest)
    verify_direct(direct, result)
    output.write_text(HEADER + "".join(
        f"{name}{extras}=={version} --hash=sha256:{digest}\n"
        for name, (version, extras, digest) in sorted(result.items())
    ))


def verify():
    pairs = (
        ("backend/requirements.txt", "backend/requirements-linux-x86_64-py312.lock"),
        ("backend/requirements-dev.txt", "backend/requirements-dev-linux-x86_64-py312.lock"),
        ("monitoring/requirements.txt", "monitoring/requirements-linux-x86_64-py312.lock"),
        ("audits/engineering/python-ci-requirements.txt", "audits/engineering/python-ci-linux-x86_64-py312.lock"),
        ("audits/engineering/pip-audit-requirements.txt", "audits/engineering/pip-audit-linux-x86_64-py312.lock"),
        ("audits/native/perfetto-requirements.txt", "audits/native/perfetto-linux-x86_64-py312.lock"),
    )
    locks = []
    for requirements, lock in pairs:
        locked = locked_requirements(ROOT / lock)
        verify_direct(direct_requirements(ROOT / requirements), locked)
        locks.append(locked)
        print(f"{lock}: {len(locked)} exact SHA256 pins")
    runtime, development, _, engineering, _, _ = locks
    verify_subset(runtime, development, "Runtime/development")
    verify_subset(development, engineering, "Development/engineering")
    print("Runtime, development and engineering share identical inherited wheel sets.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("verify")
    generation = sub.add_parser("generate")
    generation.add_argument("wheels", type=Path)
    generation.add_argument("requirements", type=Path)
    generation.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "verify":
            verify()
        else:
            generate(args.wheels, args.requirements, args.output)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
