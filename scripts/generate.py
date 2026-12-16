"""Write src/maro_api/models.py and _operations.py from spec/openapi.yaml."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import jinja2
import yaml

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "spec" / "openapi.yaml"
PACKAGE = ROOT / "src" / "maro_api"
TEMPLATES = Path(__file__).resolve().parent / "templates"
HEADER = '"""Models of the MARO REST API, generated from spec/openapi.yaml."""'
# frozen dataclasses and enums with the spec's docs, the enum members in capitals
OPTIONS = (
    "--input-file-type=openapi",
    "--output-model-type=dataclasses.dataclass",
    '--dataclass-arguments={"frozen": true, "slots": true}',
    "--target-python-version=3.13",
    "--use-union-operator",
    "--use-standard-collections",
    "--use-schema-description",
    "--use-field-description",
    "--capitalise-enum-members",
    "--disable-timestamp",
    "--no-formatters",
)
SCALARS = {"string": "str", "integer": "int", "number": "float", "boolean": "bool"}
# fields newer than API v1, which older machines leave out
LATER = {"Status": ["machine"]}


def _ref(schema: dict[str, Any]) -> str:
    return str(schema["$ref"]).rsplit("/", 1)[1]


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _kind(schema: dict[str, Any]) -> str:
    if "$ref" in schema:
        return _ref(schema)
    if "oneOf" in schema:
        return " | ".join(_kind(item) for item in schema["oneOf"])
    return "None" if schema["type"] == "null" else SCALARS[schema["type"]]


def _params(schema: dict[str, Any]) -> list[dict[str, Any]]:
    required = schema.get("required", [])
    return [
        {"name": name, "kind": _kind(prop), "required": name in required}
        for name, prop in schema["properties"].items()
    ]


def _doc(text: str) -> str:
    text = text.strip().split("\n\n")[0].replace("\n", " ")
    return text if text.endswith(".") else f"{text}."


def _operations(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """The endpoints with an operationId. The moved paths have none."""
    schemas = spec["components"]["schemas"]
    ops = []
    for path, item in spec["paths"].items():
        for method, op in item.items():
            if "operationId" not in op:
                continue
            ok = op["responses"]["200"]["content"]
            params = []
            if body := op.get("requestBody"):
                model = schemas[_ref(body["content"]["application/json"]["schema"])]
                params = _params(model)
            stream = ok.get("text/event-stream", {}).get("itemSchema")
            ops.append(
                {
                    "name": _snake(op["operationId"]),
                    "doc": _doc(op["summary"]),
                    "method": method.upper(),
                    "path": path,
                    "params": params,
                    "stream": stream,
                    "returns": None
                    if stream
                    else _ref(ok["application/json"]["schema"]),
                    "errors": sorted(
                        int(code) for code in op["responses"] if code.startswith("4")
                    ),
                }
            )
    return ops


def _events(spec: dict[str, Any], ops: list[dict[str, Any]]) -> list[dict[str, str]]:
    """The stream's events: their class, name, and the model of their data."""
    schemas = spec["components"]["schemas"]
    stream = next(op["stream"] for op in ops if op["stream"])
    events = []
    for item in stream["oneOf"]:
        name = _ref(item)
        props = schemas[name]["properties"]
        events.append(
            {
                "cls": name,
                "doc": _doc(schemas[name]["description"]),
                "event": props["event"]["const"],
                "data": _ref(props["data"]["contentSchema"]),
            }
        )
    return events


def _models(spec: dict[str, Any], events: list[dict[str, str]]) -> str:
    """Dataclasses and enums from datamodel-code-generator, without the events."""
    skip = {e["cls"] for e in events}
    schemas = {k: v for k, v in spec["components"]["schemas"].items() if k not in skip}
    for name, fields in LATER.items():
        required = [f for f in schemas[name]["required"] if f not in fields]
        schemas[name] = {**schemas[name], "required": required}
    trimmed = {
        **spec,
        "paths": {},
        "components": {**spec["components"], "schemas": schemas},
    }
    with tempfile.TemporaryDirectory() as tmp:
        source, output = Path(tmp, "openapi.yaml"), Path(tmp, "models.py")
        source.write_text(yaml.safe_dump(trimmed, sort_keys=False, allow_unicode=True))
        command = [sys.executable, "-m", "datamodel_code_generator", *OPTIONS]
        command += ["--input", str(source), "--output", str(output)]
        command += ["--custom-file-header", HEADER]
        subprocess.run(command, check=True, capture_output=True)
        models = output.read_text()
    return models.replace(
        "from enum import StrEnum", "from ._enum import OpenStrEnum"
    ).replace("(StrEnum)", "(OpenStrEnum)")


def render() -> dict[Path, str]:
    """Return the generated modules by their path."""
    spec = yaml.safe_load(SPEC.read_text())
    ops = _operations(spec)
    events = _events(spec, ops)
    models = {e["data"] for e in events} | {
        op["returns"] for op in ops if op["returns"]
    }
    params = [p for op in ops for p in op["params"]]
    models |= {kind for p in params for kind in p["kind"].split(" | ")}
    models -= {*SCALARS.values(), "None"}
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATES),
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
        undefined=jinja2.StrictUndefined,
    )
    operations = env.get_template("operations.py.j2").render(
        ops=ops, events=events, models=sorted(models)
    )
    sources = {
        PACKAGE / "models.py": _models(spec, events),
        PACKAGE / "_operations.py": operations,
    }
    return {path: _format(path, source) for path, source in sources.items()}


def _format(path: Path, source: str) -> str:
    for command in (["check", "--select", "I,F401", "--fix", "--quiet"], ["format"]):
        source = subprocess.run(
            [
                sys.executable,
                "-m",
                "ruff",
                *command,
                "--stdin-filename",
                str(path),
                "-",
            ],
            input=source,
            capture_output=True,
            text=True,
            check=True,
            cwd=ROOT,
        ).stdout
    return source


def main() -> None:
    for path, source in render().items():
        path.write_text(source)


if __name__ == "__main__":
    main()
