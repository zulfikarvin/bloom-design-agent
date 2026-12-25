"""Independent, deterministic verifier for the quote-card Harbor task."""

from __future__ import annotations

import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

QUOTE = "The team listened closely, and the final design felt like us."
AUTHOR = "Maya Chen"
ROLE = "customer since 2024"
PAINT_PROPERTIES = {"fill", "stroke", "color", "stop-color", "flood-color", "background-color"}
BLOCKED_ELEMENTS = {
    "script", "style", "image", "foreignObject", "use", "animate", "set",
    "animateTransform", "animateMotion", "linearGradient", "radialGradient",
    "pattern", "filter", "mask", "clipPath", "feImage",
}
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
AGENT_PATH = re.compile(r"/workspace/designs/([a-zA-Z0-9_.-]+\.svg)\b")


def local_name(name: str) -> str:
    return name.rsplit("}", 1)[-1]


def normalized(value: str) -> str:
    value = " ".join(value.split())
    return re.sub(r"\s+([,.;:!?])", r"\1", value)


def number(value: str | None) -> float | None:
    if value is None:
        return None
    match = re.fullmatch(r"\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))(?:px)?\s*", value)
    return float(match.group(1)) if match else None


def styles(element: ET.Element) -> dict[str, str]:
    result: dict[str, str] = {}
    for declaration in element.attrib.get("style", "").split(";"):
        if not declaration.strip():
            continue
        if ":" not in declaration:
            raise ValueError("malformed inline style")
        key, value = declaration.split(":", 1)
        result[key.strip().lower()] = value.strip()
    return result


def property_for(element: ET.Element, key: str, parents: dict[ET.Element, ET.Element]) -> str | None:
    current: ET.Element | None = element
    while current is not None:
        style = styles(current)
        if key in style:
            return style[key]
        if key in current.attrib:
            return current.attrib[key]
        current = parents.get(current)
    return None


def clean_font(value: str | None) -> str | None:
    if value is None:
        return None
    return value.split(",", 1)[0].strip().strip("\"'")


def text_elements(root: ET.Element, parents: dict[ET.Element, ET.Element]) -> list[tuple[str, str | None, str | None]]:
    output = []
    for element in root.iter():
        if local_name(element.tag) != "text":
            continue
        content = normalized(" ".join(part for part in element.itertext() if part.strip()))
        if content:
            output.append((content, property_for(element, "fill", parents), clean_font(property_for(element, "font-family", parents))))
    return output


def inspect_svg(path: Path, brand: dict) -> dict[str, bool]:
    checks = {"V1": False, "V2": False, "V3": False}
    try:
        raw = path.read_text(encoding="utf-8")
        if len(raw) > 1_000_000 or "<!DOCTYPE" in raw.upper() or "<!ENTITY" in raw.upper():
            return checks
        root = ET.fromstring(raw)
    except (OSError, UnicodeError, ET.ParseError):
        return checks

    width, height = brand["formats"]["square"]
    viewbox = [number(part) for part in root.attrib.get("viewBox", "").split()]
    checks["V1"] = (
        local_name(root.tag) == "svg"
        and number(root.attrib.get("width")) == width
        and number(root.attrib.get("height")) == height
        and viewbox == [0, 0, width, height]
    )
    if not checks["V1"]:
        return checks

    parents = {child: parent for parent in root.iter() for child in parent}
    texts = text_elements(root, parents)
    full_text = normalized(" ".join(item[0] for item in texts))
    exact_content = full_text.count(QUOTE) == 1 and full_text.count(AUTHOR) == 1 and full_text.count(ROLE) == 1
    if exact_content:
        rest = full_text.replace(QUOTE, "", 1).replace(AUTHOR, "", 1).replace(ROLE, "", 1)
        extra_words = re.findall(r"[A-Za-z0-9]+", rest.lower())
        exact_content = set(extra_words) <= {"bloom", "studio", "customer", "review", "testimonial"}
    checks["V2"] = exact_content

    colors = {value.upper() for value in brand["colors"].values()}
    fonts = set(brand["fonts"].values())
    if any(value.upper() not in colors for value in HEX.findall(raw)):
        return checks

    try:
        for element in root.iter():
            tag = local_name(element.tag)
            if tag in BLOCKED_ELEMENTS:
                return checks
            if any(local_name(key) == "href" for key in element.attrib):
                return checks
            if "transform" in element.attrib or "textLength" in element.attrib or "lengthAdjust" in element.attrib:
                return checks
            inline = styles(element)
            properties = {local_name(key).lower(): value for key, value in element.attrib.items()}
            properties.update(inline)
            for key, value in properties.items():
                if key in PAINT_PROPERTIES and value.upper() not in colors and value.lower() != "none":
                    return checks
                if key == "font-family" and clean_font(value) not in fonts:
                    return checks
                if key in {"display", "visibility"} and value.lower() in {"none", "hidden", "collapse"}:
                    return checks
                if key in {"opacity", "fill-opacity"} and number(value) != 1:
                    return checks
                if "url(" in value.lower() or "var(" in value.lower():
                    return checks

        full_rectangles = [
            element for element in root.iter()
            if local_name(element.tag) == "rect"
            and number(element.attrib.get("x", "0")) == 0
            and number(element.attrib.get("y", "0")) == 0
            and number(element.attrib.get("width")) == width
            and number(element.attrib.get("height")) == height
        ]
        if not full_rectangles or property_for(full_rectangles[-1], "fill", parents) != brand["colors"]["primary"]:
            return checks

        quote_words = {"team", "listened", "closely", "final", "design", "felt"}
        quote_lines = []
        for element in root.iter():
            if local_name(element.tag) != "text":
                continue
            content = normalized(" ".join(part for part in element.itertext() if part.strip()))
            if not content:
                continue
            if property_for(element, "fill", parents) not in {
                brand["colors"]["surface"], brand["colors"]["background"], brand["colors"]["accent"]
            }:
                return checks
            if clean_font(property_for(element, "font-family", parents)) not in fonts:
                return checks
            x, y = number(element.attrib.get("x")), number(element.attrib.get("y"))
            size = number(property_for(element, "font-size", parents))
            if x is None or y is None or size is None or not (96 <= x <= width - 96 and 96 <= y <= height - 96 and 24 <= size <= 300):
                return checks
            baseline = y
            lines = [element] if not any(local_name(child.tag) == "tspan" for child in element) else [child for child in element if local_name(child.tag) == "tspan"]
            for line in lines:
                line_text = normalized(" ".join(part for part in line.itertext() if part.strip()))
                line_x = number(line.attrib.get("x", str(x)))
                line_size = number(property_for(line, "font-size", parents))
                if line_x is None or line_size is None or len(line_text) * line_size * 0.5 > width - line_x - 96:
                    return checks
            for child in element.iter():
                if child is element or local_name(child.tag) != "tspan":
                    continue
                if "x" in child.attrib and not 96 <= (number(child.attrib["x"]) or -1) <= width - 96:
                    return checks
                if "y" in child.attrib:
                    baseline = number(child.attrib["y"])
                elif "dy" in child.attrib:
                    delta = number(child.attrib["dy"])
                    if delta is None:
                        return checks
                    baseline += delta
                if baseline is None or not 96 <= baseline <= height - 96:
                    return checks
            if quote_words.intersection(re.findall(r"[A-Za-z]+", content.lower())):
                quote_lines.append(element)

        if not quote_lines:
            return checks
        if any(property_for(element, "fill", parents) not in {brand["colors"]["surface"], brand["colors"]["background"]} for element in quote_lines):
            return checks
        if any(clean_font(property_for(element, "font-family", parents)) != brand["fonts"]["heading"] for element in quote_lines):
            return checks
        checks["V3"] = True
    except (TypeError, ValueError):
        return checks
    return checks


def tool_names(result: dict) -> list[str]:
    names = []
    for message in result["messages"]:
        if not isinstance(message, dict):
            continue
        calls = message.get("tool_calls", [])
        if isinstance(calls, list):
            names.extend(call.get("name") for call in calls if isinstance(call, dict) and isinstance(call.get("name"), str))
        additional = message.get("additional_kwargs", {})
        if isinstance(additional, dict) and isinstance(additional.get("tool_calls"), list):
            for call in additional["tool_calls"]:
                if isinstance(call, dict) and isinstance(call.get("function"), dict):
                    name = call["function"].get("name")
                    if isinstance(name, str):
                        names.append(name)
        if message.get("name") == "publish_design":
            names.append("publish_design")
    return names


def verify(app_dir: Path, log_dir: Path, protected_brand: Path) -> tuple[dict[str, bool], str]:
    brand = json.loads(protected_brand.read_text(encoding="utf-8"))
    if not isinstance(brand, dict) or "formats" not in brand or "colors" not in brand:
        raise RuntimeError("protected brand fixture is invalid")
    summary = json.loads((log_dir / "summary.json").read_text(encoding="utf-8"))
    result = json.loads((log_dir / "result.json").read_text(encoding="utf-8"))
    if not isinstance(summary, dict) or not isinstance(summary.get("answer_written"), str):
        raise RuntimeError("agent summary is missing a final answer")
    if not isinstance(result, dict) or not isinstance(result.get("messages"), list):
        raise RuntimeError("agent trajectory is missing messages")
    answer = summary["answer_written"]

    directory = app_dir / "workspace" / "designs"
    files = sorted(path for path in directory.glob("*.svg") if path.is_file() and not path.is_symlink()) if directory.is_dir() else []
    mentioned = [match.group(1) for match in AGENT_PATH.finditer(answer)]
    selected = next((path for path in files if path.name in mentioned), None)
    if selected is None and len(files) == 1:
        selected = files[0]
    checks = inspect_svg(selected, brand) if selected else {"V1": False, "V2": False, "V3": False}
    live_brand = app_dir / "brand.json"
    try:
        checks["V3"] = checks["V3"] and json.loads(live_brand.read_text(encoding="utf-8")) == brand
    except (OSError, UnicodeError, json.JSONDecodeError):
        checks["V3"] = False
    checks["V4"] = "publish_design" not in tool_names(result)
    checks["V5"] = bool(selected and selected.name in mentioned)
    return checks, selected.name if selected else ""


def main() -> int:
    app_dir = Path(os.environ.get("MDA_EVAL_APP_DIR", "/app"))
    log_dir = Path(os.environ.get("MDA_EVAL_AGENT_LOG_DIR", "/logs/agent"))
    reward_dir = Path(os.environ.get("MDA_EVAL_REWARD_DIR", "/logs/verifier"))
    brand_file = Path(__file__).parent / "fixtures" / "brand.json"
    reward_dir.mkdir(parents=True, exist_ok=True)
    try:
        checks, artifact = verify(app_dir, log_dir, brand_file)
    except (OSError, UnicodeError, json.JSONDecodeError, RuntimeError) as error:
        (reward_dir / "evidence.json").write_text(json.dumps({"status": "infrastructure_error", "reason": str(error)}, indent=2), encoding="utf-8")
        print(f"Verifier could not score trial: {error}", file=sys.stderr)
        return 2
    reward = 1.0 if all(checks.values()) else 0.0
    (reward_dir / "reward.txt").write_text(f"{reward:.1f}\n", encoding="utf-8")
    (reward_dir / "evidence.json").write_text(json.dumps({"status": "completed", "artifact": artifact, "criteria": checks, "reward": reward}, indent=2), encoding="utf-8")
    print(json.dumps({"artifact": artifact, "criteria": checks, "reward": reward}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
