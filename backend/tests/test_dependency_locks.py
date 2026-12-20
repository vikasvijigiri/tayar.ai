import hashlib
import zipfile

import pytest

from scripts import dependency_locks as locks


def test_generation_is_reproducible_and_preserves_extras(tmp_path):
    direct = tmp_path / "requirements.txt"
    direct.write_text("Demo_Pkg[extra]==1.2.3\n")
    wheel = tmp_path / "demo_pkg-1.2.3-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("demo_pkg-1.2.3.dist-info/METADATA", "Name: demo_pkg\nVersion: 1.2.3\n")
    output = tmp_path / "requirements.lock"
    locks.generate(tmp_path, direct, output)
    digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
    assert locks.locked_requirements(output) == {"demo-pkg": ("1.2.3", "[extra]", digest)}
    first = output.read_bytes()
    locks.generate(tmp_path, direct, output)
    assert output.read_bytes() == first


@pytest.mark.parametrize("line", ["package==1.0", f"package>=1.0 --hash=sha256:{'a' * 64}",
                                  "package==1.0 --hash=sha256:bad"])
def test_unhashed_or_unpinned_lock_rejected(tmp_path, line):
    path = tmp_path / "requirements.lock"
    path.write_text(line + "\n")
    with pytest.raises(ValueError, match="exact pin"):
        locks.locked_requirements(path)


def test_direct_pin_drift_fails_closed(tmp_path):
    direct = tmp_path / "requirements.txt"
    direct.write_text("demo-pkg[extra]==1.2.3\n")
    pinned = locks.direct_requirements(direct)
    for wrong in (("1.2.2", "[extra]", "a" * 64), ("1.2.3", "", "a" * 64)):
        with pytest.raises(ValueError, match="differs from direct pin"):
            locks.verify_direct(pinned, {"demo-pkg": wrong})


def test_duplicate_lock_rejected(tmp_path):
    path = tmp_path / "requirements.lock"
    path.write_text(f"demo-pkg==1 --hash=sha256:{'a'*64}\ndemo_pkg==2 --hash=sha256:{'b'*64}\n")
    with pytest.raises(ValueError, match="duplicate dependency"):
        locks.locked_requirements(path)


def test_include_cycle_rejected(tmp_path):
    path = tmp_path / "requirements.txt"
    path.write_text("-r requirements.txt\n")
    with pytest.raises(ValueError, match="Recursive requirements include"):
        locks.direct_requirements(path)


@pytest.mark.parametrize("extra_pin", [None, ("2", "", "a" * 64), ("1", "", "b" * 64)])
def test_inherited_transitive_wheel_pin_cannot_drift(extra_pin):
    base = {"transitive": ("1", "", "a" * 64)}
    extended = {} if extra_pin is None else {"transitive": extra_pin}
    with pytest.raises(ValueError, match="Development/engineering resolved wheel mismatch"):
        locks.verify_subset(base, extended, "Development/engineering")


def test_identical_inherited_wheel_pins_allow_additional_tools():
    base = {"transitive": ("1", "", "a" * 64)}
    locks.verify_subset(base, {**base, "tool": ("2", "", "b" * 64)}, "Development/engineering")
