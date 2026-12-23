#!/usr/bin/env python3
"""Can a reader read it? Checks on the text of each diagram, run by self_check.py.

Reads the file without a browser. Styles come from presentation attributes, `style="..."`,
and the page's own `<style>` rules (tag, class, id, and descendant selectors, `var()`), so
class-styled diagrams are checked like the others. Reported:

* a placeholder left from a reference or a template (`{ink}`, `[diagram-slug]`);
* text under 10px (9px for a number alone, such as a bit position);
* text whose contrast with what is painted behind it is under 4.5:1 (3:1 when large);
* a line drawn through a text, or a box painted over it;
* a text that runs past the edge of the viewBox, where it is cut;
* an SVG that is not held at its viewBox width inside a scrolling wrapper (small symbols, up to 360 wide, need none).

Decorative watermark numerals (24px or more, at 0.12 opacity or less) are skipped. So is
content under a transform other than a translate, and nested `<svg>` icons.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

import verify_geometry as geometry

MIN_TEXT = 10.0
MIN_NUMBER = 9.0
MIN_CONTRAST = 4.5
MIN_CONTRAST_LARGE = 3.0
WIDTH_MARGIN = 0.06  # how far a text may be from its estimated width
PHONE_WIDTH = 360.0
WATERMARK_SIZE = 24.0
WATERMARK_ALPHA = 0.12
FAINT_LINE = 0.25  # grid lines and hairlines below this opacity may pass behind a text
NUMBER_RE = re.compile(r"[\d:.\s\[\]–-]+")
PLACEHOLDER_RE = re.compile(r"\{\s*[a-z][a-z0-9-]*(?:\s*@\s*[\d.]+)?\s*\}")
TEMPLATE_RE = re.compile(r"\[(?:diagram-slug|type|project|diagram title|[a-z -]*description[^\]]*)\]", re.I)
FONT_ROLES = {"title", "node-name", "sublabel", "eyebrow", "arrow-label", "callout"}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
INHERITED = {
    "font-size", "font-family", "font-weight", "letter-spacing", "text-anchor", "fill", "stroke", "stroke-width",
    "fill-opacity", "stroke-opacity", "color", "text-transform", "visibility",
}
NAMED_COLORS = {
    "white": (255, 255, 255), "black": (0, 0, 0), "red": (255, 0, 0), "gray": (128, 128, 128),
    "grey": (128, 128, 128), "silver": (192, 192, 192),
}
Color = tuple[float, float, float, float]


def _blocks(css: str):
    """Yield (prelude, body) for each top-level block, matching nested braces."""
    start = depth = 0
    opened = 0
    for index, char in enumerate(css):
        if char == "{":
            if depth == 0:
                opened = index
            depth += 1
        elif char == "}" and depth:
            depth -= 1
            if depth == 0:
                yield css[start:opened].split(";")[-1].strip(), css[opened + 1 : index]
                start = index + 1


def _declarations(body: str) -> dict[str, str]:
    values = {}
    for part in re.split(r";(?![^()]*\))", body):
        name, colon, value = part.partition(":")
        if colon:
            name, value = name.strip().lower(), re.sub(r"\s*!important$", "", value.strip())
            values[name] = value
            # `font: 600 9px/1.2 var(--mono)`: the size is the first length, the family follows it.
            short = re.match(r"(.*?)((?:\d*\.)?\d+(?:px|rem|em|pt))(?:/\S+)?\s+(.+)$", value) if name == "font" else None
            if short:
                weight = re.search(r"\b(\d00|bold)\b", short.group(1))
                values.update({"font-size": short.group(2), "font-family": short.group(3),
                               "font-weight": weight.group(1) if weight else "400"})
    return values


COMPOUND_RE = re.compile(r"^(?P<tag>\*|[a-zA-Z][\w-]*)?(?P<rest>(?:[.#][\w-]+)*)$")


class Styles:
    """The page's rules that hold on a screen, and its `:root` variables."""

    def __init__(self, source: str) -> None:
        css = "\n".join(re.findall(r"<style\b[^>]*>(.*?)</style\s*>", source, re.I | re.S))
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        self.variables: dict[str, str] = {}
        self.rules: list[tuple[tuple[int, int, int, int], list, dict[str, str]]] = []
        for prelude, body in _blocks(css):
            if prelude.startswith("@"):
                continue
            declared = _declarations(body)
            for selector in prelude.split(","):
                selector = selector.strip()
                if selector in {":root", "html"}:
                    self.variables.update({k: v for k, v in declared.items() if k.startswith("--")})
                parts = [COMPOUND_RE.match(part) for part in re.sub(r"\s*>\s*", " ", selector).split()]
                if not parts or not all(parts):
                    continue
                compounds = [
                    (
                        (part.group("tag") or "*").lower(),
                        set(re.findall(r"\.([\w-]+)", part.group("rest"))),
                        set(re.findall(r"#([\w-]+)", part.group("rest"))),
                    )
                    for part in parts
                ]
                weight = (
                    sum(len(c[2]) for c in compounds), sum(len(c[1]) for c in compounds),
                    sum(c[0] != "*" for c in compounds), len(self.rules),
                )
                self.rules.append((weight, compounds, declared))
        self.rules.sort(key=lambda rule: rule[0])

    def resolve(self, value: str, depth: int = 0) -> str:
        def replace(match: re.Match[str]) -> str:
            return self.variables.get(match.group(1), match.group(2) or "")

        resolved = re.sub(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^()]*))?\)", replace, value)
        return resolved if resolved == value or depth > 5 else self.resolve(resolved, depth + 1)

    def declared(self, path: list[tuple[str, dict[str, str]]]) -> dict[str, str]:
        """What attributes, rules, and the style attribute set on the last element of *path*."""
        _tag, attrs = path[-1]
        values = {k: v for k, v in attrs.items() if k in INHERITED or k in {"opacity", "display"}}
        for _weight, compounds, declared in self.rules:
            if _matches(path, compounds):
                values.update(declared)
        values.update(_declarations(attrs.get("style", "")))
        return {name: self.resolve(value) for name, value in values.items()}


def _fits(element: tuple[str, dict[str, str]], compound) -> bool:
    tag, attrs = element
    want, classes, ids = compound
    return (
        want in {"*", tag}
        and classes <= set(attrs.get("class", "").split())
        and ids <= {attrs.get("id", "")}
    )


def _matches(path: list[tuple[str, dict[str, str]]], compounds: list) -> bool:
    if not _fits(path[-1], compounds[-1]):
        return False
    need = len(compounds) - 2
    for element in reversed(path[:-1]):
        if need < 0:
            break
        if _fits(element, compounds[need]):
            need -= 1
    return need < 0


def parse_color(value: str) -> Color | None:
    value = value.strip().lower()
    if value in {"none", "transparent"}:
        return 0.0, 0.0, 0.0, 0.0
    if value in NAMED_COLORS:
        return (*NAMED_COLORS[value], 1.0)
    if re.fullmatch(r"#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})", value):
        digits = value[1:] if len(value) > 5 else "".join(c * 2 for c in value[1:])
        channels = [int(digits[i : i + 2], 16) for i in range(0, len(digits), 2)]
        return channels[0], channels[1], channels[2], channels[3] / 255 if len(channels) == 4 else 1.0
    match = re.fullmatch(r"rgba?\(([^()]*)\)", value)
    if match:
        parts = [p for p in re.split(r"[\s,/]+", match.group(1).strip()) if p]
        try:
            numbers = [float(p.rstrip("%")) / (100 if p.endswith("%") else 1) for p in parts]
        except ValueError:
            return None
        if len(numbers) in {3, 4}:
            return numbers[0], numbers[1], numbers[2], numbers[3] if len(numbers) == 4 else 1.0
    return None


def _over(top: Color, bottom: Color) -> Color:
    alpha = top[3]
    return (*(top[i] * alpha + bottom[i] * (1 - alpha) for i in range(3)), 1.0)


def contrast(a: Color, b: Color) -> float:
    def luminance(color: Color) -> float:
        parts = [c / 255 for c in color[:3]]
        r, g, b_ = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b_

    light, dark = sorted((luminance(a), luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def _length(value: str, parent: float = 16.0) -> float | None:
    match = re.fullmatch(r"([-+]?(?:\d+\.?\d*|\.\d+))\s*(px|em|rem|pt|)", value.strip().lower())
    if not match:
        return None
    return float(match.group(1)) * {"em": parent, "rem": 16.0, "pt": 4 / 3}.get(match.group(2), 1.0)


def _opacity(style: dict[str, str], name: str) -> float:
    try:
        value = style.get(name, "1")
        return max(0.0, min(1.0, float(value.rstrip("%")) / (100 if value.endswith("%") else 1)))
    except ValueError:
        return 1.0


def _painted(style: dict[str, str], prop: str, default: str) -> Color | None:
    value = style.get(prop, default)
    if value.lower() == "currentcolor":
        value = style.get("color", "black")
    color = parse_color(value)
    if color is None:
        return None
    return (*color[:3], color[3] * _opacity(style, f"{prop}-opacity") * _opacity(style, "opacity"))


class Scene(HTMLParser):
    """Texts and shapes of each top-level SVG in paint order, with their computed styles."""

    def __init__(self, source: str) -> None:
        super().__init__(convert_charrefs=True)
        self.styles = Styles(source)
        self.svgs: list[dict] = []
        self.page: Color = (255.0, 255.0, 255.0, 1.0)
        self.path: list[tuple[str, dict[str, str]]] = []
        self.computed: list[dict[str, str]] = []
        self.offsets: list[tuple[float, float] | None] = []
        self.svg_depth = 0
        self.text: dict | None = None
        self.leftovers: list[tuple[int, str]] = []
        self.feed(source)
        self.close()

    def handle_starttag(self, tag: str, raw: list[tuple[str, str | None]]) -> None:
        attrs = {name.lower(): value or "" for name, value in raw}
        for name, value in attrs.items():
            if (PLACEHOLDER_RE.search(value) if self.svg_depth or tag == "svg" else None) or TEMPLATE_RE.search(value):
                self.leftovers.append((self.getpos()[0], f'{name}="{value[:60]}"'))
        parent = self.computed[-1] if self.computed else {}
        self.path.append((tag, attrs))
        own = self.styles.declared(self.path)
        style = {k: v for k, v in parent.items() if k in INHERITED}
        size = _length(parent.get("font-size", "16"), 16.0) or 16.0
        if "font-size" in own:
            resolved = _length(own["font-size"], size)
            own["font-size"] = f"{resolved:g}" if resolved is not None else f"{size:g}"
        style.update(own)
        style["opacity"] = f"{_opacity(own, 'opacity') * (_opacity(parent, 'opacity') if parent else 1):g}"
        if parent.get("display") == "none":
            style["display"] = "none"
        offset = self.offsets[-1] if self.offsets else (0.0, 0.0)
        if tag == "body":
            page = parse_color(own.get("background-color", own.get("background", "")))
            if page is not None and page[3] == 1.0:
                self.page = page
        if tag == "svg":
            if self.svg_depth == 0:
                wraps = any(
                    re.search(r"auto|scroll", s.get("overflow-x", s.get("overflow", ""))) for s in self.computed
                )
                self.svgs.append({"attrs": attrs, "style": style, "wrapped": wraps, "items": [],
                                  "line": self.getpos()[0]})
                offset = (0.0, 0.0)
            else:
                offset = None
            self.svg_depth += 1
        elif self.svg_depth:
            step = geometry.translation(f'transform="{attrs["transform"]}"' if "transform" in attrs else "")
            if offset is not None:
                offset = None if step is None else (offset[0] + step[0], offset[1] + step[1])
            if tag in geometry.DEFINITION_TAGS or tag == "marker":
                offset = None
        self.computed.append(style)
        self.offsets.append(offset)
        if self.svg_depth and offset is not None and style.get("display") != "none":
            self._shape(tag, attrs, style, offset)
        if tag in VOID_TAGS:
            self._pop()

    def handle_startendtag(self, tag: str, raw: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, raw)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def _pop(self) -> None:
        self.path.pop()
        self.computed.pop()
        self.offsets.pop()

    def _shape(self, tag: str, attrs: dict[str, str], style: dict[str, str], offset: tuple[float, float]) -> None:
        dx, dy = offset
        items = self.svgs[-1]["items"]

        def value(name: str, default: float | None = None) -> float | None:
            return _length(attrs[name]) if name in attrs else default

        box = segments = None
        if tag == "rect":
            if attrs.get("width") == "100%":
                color = _painted(style, "fill", "black")
                if color is not None and color[3] > 0:
                    self.svgs[-1]["paper"] = _over(color, self.svgs[-1].get("paper", self.page))
                return
            x, y, w, h = value("x", 0.0), value("y", 0.0), value("width"), value("height")
            if None not in (x, y, w, h):
                box = (x + dx, y + dy, x + w + dx, y + h + dy)
                segments = [
                    ("line", box[0], box[1], box[2], box[1]), ("line", box[0], box[3], box[2], box[3]),
                    ("line", box[0], box[1], box[0], box[3]), ("line", box[2], box[1], box[2], box[3]),
                ]
        elif tag in {"circle", "ellipse"}:
            cx, cy = value("cx", 0.0), value("cy", 0.0)
            rx = value("r") if tag == "circle" else value("rx")
            ry = value("r") if tag == "circle" else value("ry")
            if None not in (cx, cy, rx, ry):
                box = (cx - rx + dx, cy - ry + dy, cx + rx + dx, cy + ry + dy)
        elif tag in {"polygon", "polyline"}:
            values = [float(v) for v in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)", attrs.get("points", ""))]
            points = [(x + dx, y + dy) for x, y in zip(values[::2], values[1::2])]
            if len(points) > 1:
                xs, ys = zip(*points)
                box = (min(xs), min(ys), max(xs), max(ys)) if tag == "polygon" else None
                closed = points + points[:1] if tag == "polygon" else points
                segments = [("line", *a, *b) for a, b in zip(closed, closed[1:])]
        elif tag == "line":
            ends = [value(name, 0.0) for name in ("x1", "y1", "x2", "y2")]
            if None not in ends:
                segments = [("line", ends[0] + dx, ends[1] + dy, ends[2] + dx, ends[3] + dy)]
        elif tag == "path":
            parsed = geometry.path_segments(attrs.get("d", ""))
            segments = geometry.shifted(parsed, offset) if parsed else None
        elif tag == "text":
            x, y = value("x", 0.0), value("y", 0.0)
            turned = any(name in attrs for name in ("rotate", "textlength"))
            self.text = None if x is None or y is None or turned else {"depth": len(self.path), "lines": []}
            if self.text is not None:
                self._line(x + dx, y + dy, style)
            return
        elif tag == "tspan" and self.text is not None:
            if "x" in attrs or "y" in attrs or "dy" in attrs:
                last = self.text["lines"][-1]
                x, y = value("x"), value("y")
                size = _length(style.get("font-size", "16")) or 16.0
                shift = _length(attrs.get("dy", "0"), size) or 0.0
                self._line(last["x"] if x is None else x + dx, last["y"] + shift if y is None else y + dy, style)
            return
        if box is None and segments is None:
            return
        fill = _painted(style, "fill", "black") if tag not in {"line", "polyline"} else None
        stroke = _painted(style, "stroke", "none")
        width = _length(style.get("stroke-width", "1"))
        items.append({
            "kind": tag, "box": box, "segments": segments, "fill": fill, "line": self.getpos()[0],
            "stroke": stroke if width is None or width > 0 else None,
        })

    def _line(self, x: float, y: float, style: dict[str, str]) -> None:
        self.text["lines"].append({
            "kind": "text", "x": x, "y": y, "style": style, "words": "", "width": 0.0, "line": self.getpos()[0],
            "size": _length(style.get("font-size", "16")) or 16.0,
        })
        self.text["lines"][-1]["fill"] = _painted(style, "fill", "black")

    def handle_data(self, data: str) -> None:
        for match in TEMPLATE_RE.finditer(data):
            if not self.path or self.path[-1][0] not in {"style", "script"}:
                self.leftovers.append((self.getpos()[0], match.group(0)))
        if self.svg_depth and data.strip().strip("{}") in FONT_ROLES and data.strip().startswith("{"):
            self.leftovers.append((self.getpos()[0], data.strip()))
        if self.text is None or not self.computed:
            return
        line, style = self.text["lines"][-1], self.computed[-1]
        words = re.sub(r"\s+", " ", data)
        if not line["words"]:
            words = words.lstrip()
        if not words:
            return
        size = _length(style.get("font-size", "16")) or 16.0
        spacing = _length(style.get("letter-spacing", "0"), size) or 0.0
        advance = 0.62 if "mono" in style.get("font-family", "").lower() else 0.55
        line["words"] += words
        line["width"] += len(words) * (advance * size + spacing)
        if words.strip():
            line["size"] = min(line["size"], size) if line.get("seen") else size
            line["seen"] = True
            line["fill"] = _painted(style, "fill", "black")

    def handle_endtag(self, tag: str) -> None:
        if not any(name == tag for name, _attrs in self.path):
            return
        while self.path:
            name = self.path[-1][0]
            if name == "text" and self.text is not None and self.svgs:
                self.svgs[-1]["items"].extend(line for line in self.text["lines"] if line["words"].strip())
                self.text = None
            if name == "svg":
                self.svg_depth -= 1
            self._pop()
            if name == tag:
                break


def _text_box(text: dict) -> tuple[float, float, float, float]:
    anchor = text["style"].get("text-anchor", "start")
    left = text["x"] - {"middle": text["width"] / 2, "end": text["width"]}.get(anchor, 0.0)
    return left, text["y"] - 0.72 * text["size"], left + text["width"], text["y"]


def _holds(box: tuple[float, float, float, float], x: float, y: float) -> bool:
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def _is_paper(shape: dict, paper: Color) -> bool:
    return shape["fill"] is not None and shape["fill"][3] >= 0.9


def _view_box(svg: dict) -> list[float] | None:
    box = [float(v) for v in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)", svg["attrs"].get("viewbox", ""))]
    return box if len(box) == 4 else None


def _past_edge(svg: dict, text: dict, box: tuple[float, float, float, float]) -> str:
    view = _view_box(svg)
    if view is None:
        return ""
    slack = WIDTH_MARGIN * text["width"]
    past = {
        "left": view[0] - box[0] - slack, "right": box[2] - view[0] - view[2] - slack,
        "top": view[1] - box[1], "bottom": box[3] - view[1] - view[3],
    }
    side = max(past, key=past.get)
    return f"{past[side]:.0f}px past the {side} edge of the viewBox" if past[side] >= 1 else ""


def _check_texts(where: str, svg: dict, page: Color, errors: list[str]) -> None:
    items = svg["items"]
    paper = svg.get("paper", page)
    for index, text in enumerate(items):
        if text["kind"] != "text" or text["fill"] is None:
            continue
        words, size = text["words"].strip(), text["size"]
        alpha = text["fill"][3]
        if alpha == 0 or (size >= WATERMARK_SIZE and alpha <= WATERMARK_ALPHA):
            continue
        name = f"text {words[:40]!r} (line {text['line']})"
        floor = MIN_NUMBER if NUMBER_RE.fullmatch(words) else MIN_TEXT
        if size < floor:
            errors.append(f"{where}: {name} is {size:g}px; the minimum is {floor:g}px, so raise it and widen its box")
        left, top, right, bottom = _text_box(text)
        cut = _past_edge(svg, text, (left, top, right, bottom))
        if cut:
            errors.append(f"{where}: {name} runs {cut}, where it is cut; wrap it on two lines, shorten it, or move it")
        cx, cy = (left + right) / 2, (top + bottom) / 2
        behind = paper
        for shape in items[:index]:
            if shape["kind"] != "text" and shape["box"] and shape["fill"] and _holds(shape["box"], cx, cy):
                behind = _over(shape["fill"], behind)
        ratio = contrast(_over(text["fill"], behind), behind)
        bold = text["style"].get("font-weight", "400")
        heavy = bold in {"bold", "bolder"} or (bold.isdigit() and int(bold) >= 600)
        need = MIN_CONTRAST_LARGE if size >= 24 or (size >= 18.7 and heavy) else MIN_CONTRAST
        if ratio < need - 0.05:
            errors.append(
                f"{where}: {name} has a contrast of {ratio:.1f}:1 with what is behind it; it needs {need:g}:1, so use"
                " the `ink`, `muted`, or `soft` token at full opacity"
            )
        # Shrink the box, so a line that only grazes the text is left alone.
        core = (left + 2, top + 0.15 * size, right - 2, bottom - 0.08 * size)
        if core[2] <= core[0]:
            continue
        for other, shape in enumerate(items):
            if shape["kind"] == "text":
                continue
            if (
                other > index and shape["box"] and shape["fill"] and shape["fill"][3] >= 0.5
                and shape["box"][0] < core[2] and shape["box"][2] > core[0]
                and shape["box"][1] < core[3] and shape["box"][3] > core[1]
            ):
                errors.append(f"{where}: {name} is covered by the <{shape['kind']}> drawn after it at line"
                              f" {shape['line']}; move one of them, or draw the text last")
                break
            if not shape["segments"] or not shape["stroke"] or shape["stroke"][3] < FAINT_LINE:
                continue
            if not any(geometry.clip(segment, core) for segment in shape["segments"]):
                continue
            masked = other < index and any(
                _is_paper(cover, paper) and cover["box"] and cover["box"][0] <= core[0] + 4
                and cover["box"][2] >= core[2] - 4 and cover["box"][1] <= core[1] + 2 and cover["box"][3] >= core[3] - 2
                for cover in items[other + 1 : index] if cover["kind"] != "text"
            )
            if not masked:
                errors.append(
                    f"{where}: the <{shape['kind']}> at line {shape['line']} runs through {name}; move the text beside"
                    " the line, or reroute the line"
                )
                break


def _check_width(where: str, svg: dict, errors: list[str]) -> None:
    box = _view_box(svg)
    if box is None or box[2] <= PHONE_WIDTH:
        return
    held = _length(svg["style"].get("min-width", "0")) or 0.0
    if abs(held - box[2]) > 1:
        errors.append(
            f"{where}: min-width is {held:g}px and the viewBox is {box[2]:g} wide; set `min-width: {box[2]:g}px` on the"
            " svg, or its text shrinks on a narrow page"
        )
    if not svg["wrapped"]:
        errors.append(f"{where}: put the svg in a wrapper with `overflow-x: auto`, or a narrow page scrolls sideways")


def check(source: str) -> list[str]:
    scene = Scene(source)
    errors = [
        f"line {line}: placeholder left in {what}; replace it with its value (references/style-guide.md)"
        for line, what in dict.fromkeys(scene.leftovers)
    ]
    shown = [svg for svg in scene.svgs if svg["attrs"].get("aria-hidden") != "true"]
    for number, svg in enumerate(shown, 1):
        where = f"svg {number}"
        _check_width(where, svg, errors)
        _check_texts(where, svg, scene.page, errors)
    return errors
