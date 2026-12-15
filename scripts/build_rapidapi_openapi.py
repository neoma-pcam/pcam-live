"""
Build openapi_rapidapi_40.json: one RapidAPI-ready OpenAPI 3.0.3 file with all 40 domains
(17 physical / industrial + 23 non-clinical Bio-Life Science).

Sources (repository root):
  openapi_apimarket.json  17 physical domains, RapidAPI style (no servers / security)
  openapi-bio.json        23 bio domains (bio.neoma-pcam.com spec)
  openapi.json            operationIds for physical routes that lack one in the API-market file

Rules:
  * Bio entries whose path already exists as a physical path (/v1/pharma/predict,
    /v1/chemistry/predict) are listed on their same-hardware alias routes
    (/v1/bioreactor-kinematics, /v1/precision-synthesis), so every path is unique.
  * No security / securitySchemes: RapidAPI adds its own key and proxy-secret headers.
  * servers = https://api.neoma-pcam.com (the gateway serves both tracks there).
  * A bio schema that clashes with a different physical schema of the same name gets a Bio prefix.
  * OpenAPI 3.1 constructs are lowered to 3.0.3 (type lists -> nullable, numeric
    exclusiveMinimum/Maximum -> boolean form, media type keeps `example` when both
    `example` and `examples` are present).

Usage (from anywhere):
  python scripts/build_rapidapi_openapi.py            # rewrite openapi_rapidapi_40.json
  python scripts/build_rapidapi_openapi.py --check    # exit 1 if the committed file is stale

Optional validation: pip install openapi-spec-validator, then
  python -c "import json; from openapi_spec_validator import validate; validate(json.load(open('openapi_rapidapi_40.json', encoding='utf-8')))"
"""
import argparse
import copy
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_NAME = "openapi_rapidapi_40.json"
ALIAS_FOR = {"/v1/pharma/predict": "/v1/bioreactor-kinematics", "/v1/chemistry/predict": "/v1/precision-synthesis"}
EXPECTED_PATHS = 40


def load(root, name):
    with open(root / name, encoding="utf-8") as f:
        return json.load(f)


def downgrade(node):
    """Lower OpenAPI 3.1 constructs used by the sources to OpenAPI 3.0.3."""
    if isinstance(node, dict):
        if "example" in node and isinstance(node.get("examples"), dict) and "schema" in node:
            node.pop("examples")
        for ex, bound in (("exclusiveMinimum", "minimum"), ("exclusiveMaximum", "maximum")):
            v = node.get(ex)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                node[bound] = v
                node[ex] = True
        t = node.get("type")
        if isinstance(t, list):
            rest = [x for x in t if x != "null"]
            if len(rest) == 1:
                node["type"] = rest[0]
            else:
                node.pop("type")
                node["anyOf"] = [{"type": x} for x in rest]
            if "null" in t:
                node["nullable"] = True
        for v in list(node.values()):
            downgrade(v)
    elif isinstance(node, list):
        for v in node:
            downgrade(v)


def build(root):
    apm, bio, full = load(root, "openapi_apimarket.json"), load(root, "openapi-bio.json"), load(root, "openapi.json")

    # Schemas: union; clashing bio schemas get a Bio prefix.
    schemas = copy.deepcopy(apm["components"]["schemas"])
    rename = {}
    for name, sch in bio["components"]["schemas"].items():
        if name in schemas and schemas[name] != sch:
            rename[name] = "Bio" + name
            schemas["Bio" + name] = copy.deepcopy(sch)
        elif name not in schemas:
            schemas[name] = copy.deepcopy(sch)

    def fix_refs(node):
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
                n = ref.rsplit("/", 1)[1]
                if n in rename:
                    node["$ref"] = "#/components/schemas/" + rename[n]
            for v in node.values():
                fix_refs(v)
        elif isinstance(node, list):
            for v in node:
                fix_refs(v)

    # Paths: physical first (operationIds filled from openapi.json), then bio.
    paths = {}
    for p, item in apm["paths"].items():
        item = copy.deepcopy(item)
        for m, op in item.items():
            if not op.get("operationId"):
                op["operationId"] = full["paths"][p][m]["operationId"]
        paths[p] = item
    bio_count = 0
    for p, item in bio["paths"].items():
        if p == "/v1/telemetry":
            continue
        item = copy.deepcopy(item)
        fix_refs(item)
        for op in item.values():
            op.pop("security", None)
        target = p
        if p in paths:
            if p not in ALIAS_FOR:
                raise SystemExit(f"bio path {p} clashes with a physical path and has no alias route")
            target = ALIAS_FOR[p]
            for op in item.values():
                op["description"] = (
                    op.get("description", "")
                    + f" Same hardware measurement as `{p}` (alias route); the response reports `track: PHYSICAL_INDUSTRIAL`."
                ).strip()
        if target in paths:
            raise SystemExit(f"duplicate path {target}")
        paths[target] = item
        bio_count += 1

    # Tags: physical first, then bio; only tags in use.
    tags, seen = [], set()
    for t in apm.get("tags", []) + bio.get("tags", []):
        if t["name"] not in seen:
            tags.append(copy.deepcopy(t))
            seen.add(t["name"])
    used = {t for item in paths.values() for op in item.values() for t in op.get("tags", [])}
    tags = [t for t in tags if t["name"] in used]
    for t in sorted(used - {t["name"] for t in tags}):
        tags.append({"name": t})

    desc = apm["info"]["description"].replace(
        "Track B (23 Bio-Life Science domains): /bio/docs (/openapi-bio.json).",
        "This file covers both tracks: Track A (17 physical / industrial domains) and Track B "
        "(23 non-clinical Bio-Life Science R&D domains, scalar-only inputs, no personal or patient data).",
    )
    desc += (
        "\n\n### Access through RapidAPI\nCall every route with your RapidAPI key; RapidAPI adds its own headers. "
        "A call that cannot be measured returns HTTP 503 HARDWARE_MEASUREMENT_UNAVAILABLE instead of a value. "
        "`/v1/bioreactor-kinematics` and `/v1/precision-synthesis` are the Track B listings of the same hardware "
        "routes as `/v1/pharma/predict` and `/v1/chemistry/predict`."
    )

    spec = {
        "openapi": "3.0.3",
        "info": {
            "title": "NEOMA P-CAM v7.0.0 — 40-Domain Analog HIL Cluster API (17 Physical + 23 Bio-Life Science)",
            "version": apm["info"]["version"],
            "description": desc,
        },
        "servers": [{"url": "https://api.neoma-pcam.com", "description": "NEOMA P-CAM gateway (both tracks)"}],
        "tags": tags,
        "paths": paths,
        "components": {"schemas": schemas},
    }
    for k in ("contact", "license", "termsOfService"):
        if k in apm["info"]:
            spec["info"][k] = apm["info"][k]

    downgrade(spec)

    # Checks.
    ids = [op["operationId"] for item in paths.values() for op in item.values()]
    if len(ids) != len(set(ids)):
        raise SystemExit("duplicate operationId")
    if len(paths) != EXPECTED_PATHS:
        raise SystemExit(f"expected {EXPECTED_PATHS} paths, got {len(paths)}")
    missing = set(re.findall(r'"#/components/schemas/([^"]+)"', json.dumps(spec))) - set(schemas)
    if missing:
        raise SystemExit(f"unresolved schema refs: {sorted(missing)}")

    # Drop schemas nothing references (e.g. telemetry-only types).
    while True:
        text = json.dumps(spec["paths"]) + json.dumps(spec["components"]["schemas"])
        used_s = set(re.findall(r'"#/components/schemas/([^"]+)"', text))
        unused = [n for n in spec["components"]["schemas"] if n not in used_s]
        if not unused:
            break
        for n in unused:
            del spec["components"]["schemas"][n]

    summary = (
        f"paths {len(paths)} (physical {len(apm['paths'])}, bio {bio_count}), "
        f"tags {len(tags)}, schemas {len(spec['components']['schemas'])}, renamed {rename or 'none'}"
    )
    return spec, summary


def render(spec):
    # CRLF, like the other openapi*.json files in this repository.
    return (json.dumps(spec, ensure_ascii=False, indent=2) + "\n").replace("\n", "\r\n").encode("utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, default=ROOT, help="repository root (default: this script's repo)")
    ap.add_argument("--out", default=OUT_NAME, help=f"output file name in the root (default: {OUT_NAME})")
    ap.add_argument("--check", action="store_true", help="do not write; exit 1 if the output file is stale")
    args = ap.parse_args()

    spec, summary = build(args.root)
    data = render(spec)
    out = args.root / args.out
    if args.check:
        current = out.read_bytes() if out.exists() else b""
        if current != data:
            print(f"{args.out} is out of date: run python scripts/build_rapidapi_openapi.py")
            return 1
        print(f"{args.out} is up to date ({summary})")
        return 0
    out.write_bytes(data)
    print(f"wrote {args.out}: {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
