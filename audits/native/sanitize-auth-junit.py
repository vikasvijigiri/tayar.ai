"""Produce evidence of actual Maestro execution without publishing credential-bearing XML."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def sanitize(root):
    if root.tag not in ("testsuite", "testsuites"):
        raise ValueError("Unexpected JUnit root")
    # Preserve evidence of all executed test cases and every failure, error or skip;
    # omit names, output, stack traces, properties and any other raw values.
    cases = list(root.iter("testcase"))
    if not cases:
        raise ValueError("No executed JUnit test cases")
    counts = {tag: 0 for tag in ("failure", "error", "skipped")}
    report = ET.Element("testsuite", {"name": "authenticated-navigation", "tests": str(len(cases))})
    for index, source in enumerate(cases, start=1):
        case = ET.SubElement(report, "testcase", {"name": f"authenticated-navigation-{index}"})
        for tag in counts:
            if source.find(tag) is not None:
                counts[tag] += 1
                ET.SubElement(case, tag, {"message": "Details withheld from public artifacts"})
    # An inconsistent summary must not be normalized into an all-pass report.
    for container in root.iter():
        if container.tag not in ("testsuite", "testsuites"):
            continue
        descendants = list(container.iter("testcase"))
        if "tests" in container.attrib and int(container.attrib["tests"]) != len(descendants):
            raise ValueError("Inconsistent JUnit test count")
        for attribute, tag in (("failures", "failure"), ("errors", "error"), ("skipped", "skipped")):
            if attribute in container.attrib:
                actual = sum(case.find(tag) is not None for case in descendants)
                if int(container.attrib[attribute]) != actual:
                    raise ValueError("Inconsistent JUnit outcome count")
    report.set("failures", str(counts["failure"]))
    report.set("errors", str(counts["error"]))
    report.set("skipped", str(counts["skipped"]))
    return report, not any(counts.values())


def main():
    source, dest = map(Path, sys.argv[1:3])
    dest.unlink(missing_ok=True)
    try:
        report, passed = sanitize(ET.parse(source).getroot())
        ET.ElementTree(report).write(dest, encoding="utf-8", xml_declaration=True)
    except Exception:
        # Never expose parser error contents from private JUnit.
        raise SystemExit("Could not validate private authenticated JUnit evidence")
    if not passed:
        raise SystemExit("Authenticated navigation did not pass all JUnit tests")


if __name__ == "__main__":
    main()
