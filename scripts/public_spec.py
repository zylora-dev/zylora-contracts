"""Write the copy of the API spec that is published on the docs site.

    python scripts/public_spec.py ../apps/docs/public/openapi.yaml

The full spec also describes routes that only the dashboard uses, incoming provider webhooks
and which GPU provider runs an instance. None of that belongs in the public copy.
"""

import sys
from pathlib import Path

import yaml

PRIVATE_PATHS = (
    "/v1/dashboard/",
    "/v1/monitoring/",
    "/v1/startups/",
    "/v1/billing/daily-spend",
    "/v1/billing/spend-by-function",
)


def private(path: str) -> bool:
    return path.startswith(PRIVATE_PATHS) or "/webhooks/{provider}" in path or path.endswith("/webhooks/clerk")


def references(node, found: set[str]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "$ref" and isinstance(value, str):
                found.add(value)
            else:
                references(value, found)
    elif isinstance(node, list):
        for value in node:
            references(value, found)


def public(spec: dict) -> dict:
    spec["paths"] = {path: item for path, item in spec["paths"].items() if not private(path)}
    spec["servers"] = [s for s in spec["servers"] if "staging" not in s["url"]]

    instance = spec["components"]["schemas"]["Instance"]
    instance["properties"].pop("provider")
    instance["required"].remove("provider")

    # Keep only what the remaining routes use, so dropped schemas do not leak through.
    used: set[str] = set()
    references({k: v for k, v in spec.items() if k != "components"}, used)
    queue = list(used)
    while queue:
        _, _, kind, name = queue.pop().split("/")
        nested: set[str] = set()
        references(spec["components"][kind][name], nested)
        queue += nested - used
        used |= nested
    for kind, entries in spec["components"].items():
        if kind != "securitySchemes":
            spec["components"][kind] = {
                name: value for name, value in entries.items() if f"#/components/{kind}/{name}" in used
            }
    return spec


def main() -> None:
    source = Path(__file__).parent.parent / "openapi" / "zylora.yaml"
    spec = public(yaml.safe_load(source.read_text(encoding="utf-8")))
    text = yaml.safe_dump(spec, sort_keys=False, allow_unicode=True, width=100)
    Path(sys.argv[1]).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
