"""Check the repository's Backstage catalog shape/relationships before import."""

import argparse
import re
from pathlib import Path
from urllib.parse import urlsplit

import yaml

ENTITY_NAME = re.compile(r"[a-z0-9][a-z0-9._-]*[a-z0-9]")
OWNER = "user:default/vikasvijigiri"
REQUIRED = {
    "system:default/tayar",
    "component:default/tayar-api",
    "component:default/tayar-android",
    "resource:default/tayar-firestore",
    "resource:default/tayar-firebase-auth",
}
# These dependencies describe the configured Firebase architecture rather than
# granting any access or representing an externally verified deployment.
REQUIRED_DEPS = {
    "component:default/tayar-api": {
        "resource:default/tayar-firestore", "resource:default/tayar-firebase-auth",
    },
    "component:default/tayar-android": {
        "component:default/tayar-api", "resource:default/tayar-firebase-auth",
    },
}


def validate(documents):
    entities = {}
    for entity in documents:
        if not isinstance(entity, dict) or entity.get("apiVersion") != "backstage.io/v1alpha1":
            raise ValueError("Invalid Backstage entity envelope")
        kind = entity.get("kind")
        metadata, spec = entity.get("metadata"), entity.get("spec")
        if kind not in {"System", "Component", "Resource"}:
            raise ValueError("Unsupported Backstage entity kind")
        if not isinstance(metadata, dict) or not isinstance(spec, dict):
            raise ValueError("Missing metadata or spec")
        name = metadata.get("name")
        if not isinstance(name, str) or not ENTITY_NAME.fullmatch(name):
            raise ValueError("Invalid entity name")
        if metadata.get("namespace", "default") != "default":
            raise ValueError("Unexpected catalog namespace")
        reference = f"{kind.lower()}:default/{name}"
        if reference in entities:
            raise ValueError("Duplicate entity")
        if spec.get("owner") != OWNER:
            raise ValueError("Missing or unexpected owner reference")
        if kind != "System":
            if not isinstance(spec.get("type"), str) or not spec["type"]:
                raise ValueError("Missing entity type")
            if spec.get("system") != "tayar":
                raise ValueError("Unexpected or missing system relationship")
        if kind == "Component" and spec.get("lifecycle") != "experimental":
            raise ValueError("Catalog must not imply a verified production release")
        for link in metadata.get("links", []):
            if not isinstance(link, dict) or not isinstance(link.get("url"), str):
                raise ValueError("Malformed documentation link")
            url = urlsplit(link["url"])
            if (url.scheme != "https" or url.netloc != "github.com" or
                    not (url.path == "/vikasvijigiri/tayar.ai" or
                         url.path.startswith("/vikasvijigiri/tayar.ai/")) or
                    url.query or url.fragment):
                raise ValueError("Unapproved or credential-bearing catalog link")
        entities[reference] = spec
    if not REQUIRED.issubset(entities):
        raise ValueError("Required catalog entities missing")
    for reference, spec in entities.items():
        dependencies = spec.get("dependsOn", [])
        if not isinstance(dependencies, list) or any(not isinstance(d, str) for d in dependencies):
            raise ValueError("Invalid dependency list")
        if len(set(dependencies)) != len(dependencies):
            raise ValueError("Duplicate dependency reference")
        if any(d not in entities or d == reference for d in dependencies):
            raise ValueError("Unresolved or self-referencing dependency")
        if not REQUIRED_DEPS.get(reference, set()).issubset(dependencies):
            raise ValueError("Required system dependencies absent")
    return sorted(entities)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    args = parser.parse_args()
    try:
        with args.catalog.open(encoding="utf-8") as stream:
            entities = validate(list(yaml.safe_load_all(stream)))
    except (OSError, ValueError, yaml.YAMLError) as exc:
        parser.exit(1, f"Catalog validation failed: {type(exc).__name__}\n")
    # This checks source contracts only; runtime catalog ingestion is separate.
    print(f"Validated {len(entities)} catalog entities (source descriptor only).")


if __name__ == "__main__":
    main()
