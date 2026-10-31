"""Validate every PBIR JSON file against Microsoft's versioned JSON schemas and model bindings."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urldefrag
from urllib.request import urlopen

from jsonschema import Draft7Validator
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[1] / "powerbi"
CACHE = ROOT / "schemas"
MANIFEST = CACHE / "manifest.json"


def validate(refresh=False):
    CACHE.mkdir(exist_ok=True)
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}

    def retrieve(uri):
        uri = urldefrag(uri)[0]
        entry = manifest.get(uri)
        if entry is None:
            if not refresh or not uri.startswith("https://developer.microsoft.com/json-schemas/fabric/"):
                raise ValueError("Schema is not cached: " + uri)
            url = uri.replace(
                "https://developer.microsoft.com/json-schemas/fabric/",
                "https://raw.githubusercontent.com/microsoft/json-schemas/main/fabric/",
            )
            # Microsoft's embedded schema has historically used either punctuation in its ID.
            try:
                with urlopen(url, timeout=25) as r:
                    data = r.read()
            except Exception:
                if "schema.embedded.json" not in url:
                    raise
                with urlopen(url.replace("schema.embedded.json", "schema-embedded.json"), timeout=25) as r:
                    data = r.read()
            filename = hashlib.sha256(uri.encode()).hexdigest() + ".json"
            (CACHE / filename).write_bytes(data)
            entry = {"file": filename, "sha256": hashlib.sha256(data).hexdigest(), "source": url}
            manifest[uri] = entry
            parsed = json.loads(data)
            if parsed.get("$id"):
                manifest.setdefault(parsed["$id"], entry)
        data = (CACHE / entry["file"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError("Schema checksum mismatch")
        return Resource.from_contents(json.loads(data))

    registry = Registry(retrieve=retrieve)
    count = 0
    for path in (ROOT / "START.Report/definition").rglob("*.json"):
        document = json.loads(path.read_text())
        uri = document.get("$schema")
        if uri:
            schema = retrieve(uri)
            Draft7Validator(schema.contents, registry=registry.with_resource(uri, schema)).validate(document)
            count += 1
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    model = json.loads((ROOT / "model-contract.json").read_text())
    for path in (ROOT / "START.Report/definition").rglob("visual.json"):
        visual = json.loads(path.read_text())
        for state in visual.get("visual", {}).get("query", {}).get("queryState", {}).values():
            for p in state["projections"]:
                field = p["field"]
                kind = "Measure" if "Measure" in field else "Column"
                ref = field[kind]
                entity, prop = ref["Expression"]["SourceRef"]["Entity"], ref["Property"]
                if entity not in model["tables"] or prop not in (
                    model["measures"] if kind == "Measure" else model["tables"][entity]
                ):
                    raise ValueError(f"Unresolved model field: {entity}.{prop}")
    print(f"Validated {count} PBIR documents and all visual field bindings")
    return count


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--refresh-schemas", action="store_true")
    validate(p.parse_args().refresh_schemas)
