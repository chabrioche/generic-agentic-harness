#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from WaveDrom JSON.

Trust boundary: this program parses bounded text. It never evaluates, renders,
fetches, or executes WaveDrom, JavaScript, URLs, or label content. The source
is read with a small JSON parser of its own that also accepts the relaxed
object-literal form the WaveDrom editor saves (unquoted keys, single-quoted
strings, comments, trailing commas); nothing in it is ever run. Every signal
name, data value, edge label, and header text is untrusted data, emitted only
as inert text. Styling and configuration other than ``hscale`` are discarded.

The digest lists the signals (with their groups), the state of every signal on
every cycle, the bus values with the cycle each one starts on, the cycle
count, the edges (causality arrows), and budget flags for the Timing type
(references/type-timing.md): at most 8 signals, 16 cycles, and 3 arrows.

Usage:
    python3 wavedrom_extract.py <file.json> [--json] [--max-rows N]
                                [--out PATH]

Exit codes: 0 success, 2 unreadable, malformed, unsupported, or over limits.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, NoReturn


MAX_SOURCE_BYTES = 1024 * 1024
MAX_DEPTH = 64
MAX_SIGNALS = 512
MAX_WAVE_CHARS = 4096
MAX_CYCLES = 4096
MAX_PERIOD = 64
MAX_EDGES = 512
MAX_TEXT = 512
# Timing type budget (references/type-timing.md). Larger sources are kept and
# flagged OVER; the redraw splits instead of the extractor truncating.
RECOMMENDED_SIGNALS = 8
RECOMMENDED_CYCLES = 16
RECOMMENDED_ARROWS = 3
SUFFIXES = {".json", ".json5"}

# Wave characters and the state each one means. Data characters ('=', '2'-'9')
# open a bus segment and take the next item from `data`.
LEVELS = {
    "0": "0",
    "1": "1",
    "l": "0",
    "L": "0",
    "h": "1",
    "H": "1",
    "x": "X",
    "z": "Z",
    "u": "U",
    "d": "D",
    "p": "P",
    "P": "P",
    "n": "N",
    "N": "N",
}
CLOCK_CHARS = set("pPnN")
DATA_CHARS = set("=23456789")
EXTEND_CHARS = set(".|")
WAVE_CHARS = set(LEVELS) | DATA_CHARS | EXTEND_CHARS
STATE_HELP = (
    "P rising-edge clock, N falling-edge clock, 1 high, 0 low, X unknown, "
    "Z high impedance, U pull-up, D pull-down, =value bus value"
)
EDGE_RE = re.compile(r"^(\S)([-~|<>+]+)(\S)(?:\s+(.*))?$", re.DOTALL)


class ExtractError(Exception):
    """An input the extractor refuses. `main()` reports it and exits 2."""


def _fail(message: str) -> NoReturn:
    raise ExtractError(message)


def _configure_stdout_utf8() -> None:
    """Emit digests as UTF-8 even when Windows selects a legacy codepage."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors="strict")


# --------------------------------------------------------------------------
# Relaxed JSON reader. A strict JSON document parses the same as json.loads;
# the WaveDrom editor's object-literal form is accepted as data, never run.
# --------------------------------------------------------------------------

_IDENT_START = re.compile(r"[A-Za-z_$]")
_IDENT = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*")
_NUMBER = re.compile(
    r"[+-]?(?:0[xX][0-9a-fA-F]+|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?|Infinity|NaN)"
)
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


class _Reader:
    def __init__(self, text: str) -> None:
        self.text = text
        self.pos = 0

    def _line(self) -> int:
        return self.text.count("\n", 0, self.pos) + 1

    def error(self, message: str) -> NoReturn:
        _fail(f"malformed source at line {self._line()}: {message}")

    def skip(self) -> None:
        text, n = self.text, len(self.text)
        while self.pos < n:
            ch = text[self.pos]
            if ch in " \t\r\n\f\v\ufeff\u00a0\u2028\u2029":
                self.pos += 1
            elif text.startswith("//", self.pos):
                end = text.find("\n", self.pos)
                self.pos = n if end < 0 else end + 1
            elif text.startswith("/*", self.pos):
                end = text.find("*/", self.pos + 2)
                if end < 0:
                    self.error("unterminated comment")
                self.pos = end + 2
            else:
                break

    def value(self, depth: int) -> Any:
        if depth > MAX_DEPTH:
            _fail(f"nesting deeper than {MAX_DEPTH} levels")
        self.skip()
        if self.pos >= len(self.text):
            self.error("unexpected end of input")
        ch = self.text[self.pos]
        if ch == "{":
            return self.obj(depth)
        if ch == "[":
            return self.arr(depth)
        if ch in "\"'":
            return self.string()
        match = _NUMBER.match(self.text, self.pos)
        if match:
            self.pos = match.end()
            return self._number(match.group(0))
        match = _IDENT.match(self.text, self.pos)
        if match:
            word = match.group(0)
            self.pos = match.end()
            if word == "true":
                return True
            if word == "false":
                return False
            if word == "null":
                return None
            self.error(f"unexpected word {word[:40]!r}")
        self.error(f"unexpected character {ch!r}")

    def _number(self, token: str) -> float | int:
        body = token.lstrip("+-")
        sign = -1 if token.startswith("-") else 1
        if body[:2] in ("0x", "0X"):
            return sign * int(body, 16)
        if body in ("Infinity", "NaN"):
            self.error(f"non-finite number {token}")
        number = float(body)
        if not math.isfinite(number):
            self.error(f"non-finite number {token[:40]}")
        if re.fullmatch(r"\d+", body):
            return sign * int(body)
        return sign * number

    def string(self) -> str:
        quote = self.text[self.pos]
        self.pos += 1
        out: list[str] = []
        text, n = self.text, len(self.text)
        while self.pos < n:
            ch = text[self.pos]
            if ch == quote:
                self.pos += 1
                return "".join(out)
            if ch == "\\":
                self.pos += 1
                if self.pos >= n:
                    break
                esc = text[self.pos]
                if esc == "u":
                    digits = text[self.pos + 1 : self.pos + 5]
                    if not re.fullmatch(r"[0-9a-fA-F]{4}", digits):
                        self.error("bad \\u escape")
                    out.append(chr(int(digits, 16)))
                    self.pos += 5
                    continue
                if esc == "\n":
                    self.pos += 1
                    continue
                out.append(_ESCAPES.get(esc, esc))
                self.pos += 1
                continue
            if ch == "\n":
                self.error("line break inside a string")
            out.append(ch)
            self.pos += 1
        self.error("unterminated string")

    def key(self) -> str:
        self.skip()
        if self.pos < len(self.text) and self.text[self.pos] in "\"'":
            return self.string()
        match = _IDENT.match(self.text, self.pos)
        if not match:
            self.error("expected an object key")
        self.pos = match.end()
        return match.group(0)

    def obj(self, depth: int) -> dict[str, Any]:
        self.pos += 1
        result: dict[str, Any] = {}
        while True:
            self.skip()
            if self.pos < len(self.text) and self.text[self.pos] == "}":
                self.pos += 1
                return result
            key = self.key()
            self.skip()
            if self.pos >= len(self.text) or self.text[self.pos] != ":":
                self.error("expected ':' after an object key")
            self.pos += 1
            result[key] = self.value(depth + 1)
            self.skip()
            if self.pos < len(self.text) and self.text[self.pos] == ",":
                self.pos += 1
                continue
            if self.pos < len(self.text) and self.text[self.pos] == "}":
                self.pos += 1
                return result
            self.error("expected ',' or '}' in an object")

    def arr(self, depth: int) -> list[Any]:
        self.pos += 1
        result: list[Any] = []
        while True:
            self.skip()
            if self.pos < len(self.text) and self.text[self.pos] == "]":
                self.pos += 1
                return result
            result.append(self.value(depth + 1))
            self.skip()
            if self.pos < len(self.text) and self.text[self.pos] == ",":
                self.pos += 1
                continue
            if self.pos < len(self.text) and self.text[self.pos] == "]":
                self.pos += 1
                return result
            self.error("expected ',' or ']' in an array")


def parse_source(text: str) -> Any:
    reader = _Reader(text)
    result = reader.value(0)
    reader.skip()
    if reader.pos != len(text):
        reader.error("trailing content after the document")
    return result


def _read_bounded(path: Path) -> str:
    try:
        with path.open("rb") as source:
            data = source.read(MAX_SOURCE_BYTES + 1)
    except OSError as error:
        _fail(f"{path}: {error}")
    if len(data) > MAX_SOURCE_BYTES:
        _fail(f"source exceeds the {MAX_SOURCE_BYTES // (1024 * 1024)} MiB limit")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        _fail(f"{path.name}: source is not valid UTF-8 text")


# --------------------------------------------------------------------------
# WaveDrom model
# --------------------------------------------------------------------------


def _text(value: Any, what: str) -> str:
    """Flatten a name, label, or JsonML header to inert text."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return f"{value:g}" if isinstance(value, float) else str(value)
    if isinstance(value, str):
        text = value
    elif isinstance(value, list):
        # JsonML: ["tspan", {attrs}, "text", ...]. Keep only the strings that
        # are content, never the tag names or attributes.
        parts: list[str] = []

        def walk(node: Any, depth: int) -> None:
            if depth > MAX_DEPTH:
                _fail(f"{what}: nesting deeper than {MAX_DEPTH} levels")
            if isinstance(node, str):
                parts.append(node)
            elif isinstance(node, list):
                children = node[1:] if node and isinstance(node[0], str) else node
                for child in children:
                    if not isinstance(child, dict):
                        walk(child, depth + 1)
            elif isinstance(node, (int, float)) and not isinstance(node, bool):
                parts.append(str(node))

        walk(value, 0)
        text = "".join(parts)
    else:
        _fail(f"{what}: expected text, got {type(value).__name__}")
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text)
    if len(text) > MAX_TEXT:
        text = text[:MAX_TEXT] + "…"
    return text


def _positive_int(value: Any, what: str, default: int) -> int:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"{what}: expected a number")
    if value != int(value) or not 1 <= value <= MAX_PERIOD:
        _fail(f"{what}: expected a whole number from 1 to {MAX_PERIOD}, got {value:g}")
    return int(value)


def _phase(value: Any, what: str) -> float:
    if value is None:
        return 0.0
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"{what}: expected a number")
    if not math.isfinite(value) or abs(value) > MAX_CYCLES:
        _fail(f"{what}: out of range")
    return float(value)


def _data_items(value: Any, name: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return value.split()
    if isinstance(value, list):
        return [_text(item, f"signal {name!r} data") for item in value]
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return [_text(value, f"signal {name!r} data")]
    _fail(f"signal {name!r}: data must be a list or a string")


def _expand(name: str, wave: str, period: int, data: list[str]) -> tuple[list[str], list[dict[str, Any]], dict[str, int]]:
    """Per-cycle states, bus segments, and counters for one wave string."""
    states: list[str] = []
    segments: list[dict[str, Any]] = []
    notes = {"gaps": 0, "missing_data": 0, "leading_extend": 0}
    current = None
    data_index = 0
    for index, ch in enumerate(wave):
        if ch not in WAVE_CHARS:
            _fail(f"signal {name!r}: unsupported wave character {ch!r} at position {index}")
        if ch in EXTEND_CHARS:
            if ch == "|":
                notes["gaps"] += 1
            if current is None:
                notes["leading_extend"] += 1
                current = "X"
            if segments and segments[-1]["open"]:
                segments[-1]["cycles"] += period
        elif ch in DATA_CHARS:
            if data_index < len(data):
                value = data[data_index]
            else:
                value = ""
                notes["missing_data"] += 1
            data_index += 1
            current = "=" + value
            if segments:
                segments[-1]["open"] = False
            segments.append(
                {"start": len(states), "cycles": period, "value": value, "open": True}
            )
        else:
            current = LEVELS[ch]
            if segments:
                segments[-1]["open"] = False
        states.extend([current] * period)
        if len(states) > MAX_CYCLES:
            _fail(f"signal {name!r}: more than {MAX_CYCLES} cycles")
    for segment in segments:
        del segment["open"]
    notes["unused_data"] = max(0, len(data) - data_index)
    return states, segments, notes


def _kind(wave: str) -> str:
    chars = {ch for ch in wave if ch not in EXTEND_CHARS}
    if chars & DATA_CHARS:
        return "bus"
    if chars and chars <= CLOCK_CHARS:
        return "clock"
    return "1-bit"


def build_ir(source: Any, label: str) -> dict[str, Any]:
    if isinstance(source, list):
        source = {"signal": source}
    if not isinstance(source, dict) or "signal" not in source:
        _fail("not a WaveDrom document: expected an object with a 'signal' list")
    if not isinstance(source["signal"], list):
        _fail("'signal' must be a list")

    signals: list[dict[str, Any]] = []
    groups: list[dict[str, Any]] = []
    spacers = 0
    node_lanes: list[dict[str, Any]] = []
    discarded: dict[str, int] = {}

    def walk(
        items: list[Any], path: list[str], owners: list[dict[str, Any]], depth: int
    ) -> None:
        nonlocal spacers
        if depth > MAX_DEPTH:
            _fail(f"groups nested deeper than {MAX_DEPTH} levels")
        for item in items:
            if isinstance(item, list):
                children = item
                group_path = path
                group_owners = owners
                if item and isinstance(item[0], str):
                    group_path = path + [_text(item[0], "group name") or "(unnamed)"]
                    children = item[1:]
                    group = {"path": "/".join(group_path), "signals": 0}
                    groups.append(group)
                    group_owners = owners + [group]
                walk(children, group_path, group_owners, depth + 1)
            elif isinstance(item, dict):
                if "wave" not in item:
                    spacers += 1
                    node = item.get("node")
                    if node is not None:
                        # A node-only lane: no wave, but its nodes anchor edges.
                        if not isinstance(node, str):
                            _fail("node-only lane: 'node' must be a string")
                        if len(node) > MAX_WAVE_CHARS:
                            _fail(f"node-only lane: node longer than {MAX_WAVE_CHARS} characters")
                        node_lanes.append(
                            {
                                "name": _text(item.get("name"), "node-only lane name"),
                                "node": node,
                                "period": _positive_int(
                                    item.get("period"), "node-only lane period", 1
                                ),
                            }
                        )
                    continue
                signal_index = len(signals)
                if signal_index >= MAX_SIGNALS:
                    _fail(f"more than {MAX_SIGNALS} signals")
                name = _text(item.get("name"), f"signal {signal_index} name")
                wave = item.get("wave")
                if not isinstance(wave, str):
                    _fail(f"signal {name or signal_index!r}: 'wave' must be a string")
                if len(wave) > MAX_WAVE_CHARS:
                    _fail(f"signal {name!r}: wave longer than {MAX_WAVE_CHARS} characters")
                period = _positive_int(item.get("period"), f"signal {name!r} period", 1)
                phase = _phase(item.get("phase"), f"signal {name!r} phase")
                data = _data_items(item.get("data"), name)
                states, segments, notes = _expand(name, wave, period, data)
                node = item.get("node")
                if node is not None and not isinstance(node, str):
                    _fail(f"signal {name!r}: 'node' must be a string")
                for key in item:
                    if key not in {"name", "wave", "data", "period", "phase", "node"}:
                        discarded[key] = discarded.get(key, 0) + 1
                signals.append(
                    {
                        "index": signal_index,
                        "name": name,
                        "group": "/".join(path),
                        "kind": _kind(wave),
                        "wave": wave,
                        "period": period,
                        "phase": phase,
                        "node": node or "",
                        "states": states,
                        "segments": segments,
                        "notes": notes,
                    }
                )
                for group in owners:
                    group["signals"] += 1
            elif isinstance(item, str):
                # A bare string outside a group's first slot is not a signal.
                discarded["stray text"] = discarded.get("stray text", 0) + 1
            elif item is None:
                spacers += 1
            else:
                _fail(f"unexpected {type(item).__name__} in the signal list")

    walk(source["signal"], [], [], 0)

    cycles = max((len(signal["states"]) for signal in signals), default=0)
    hscale = None
    config = source.get("config")
    if isinstance(config, dict) and "hscale" in config:
        hscale = _positive_int(config.get("hscale"), "config.hscale", 1)

    # Nodes: each non-'.' character in a signal's `node` string names a point
    # at that signal and wave position (times the period).
    # Node-only lanes (no wave) count too, after the signals.
    nodes: dict[str, dict[str, Any]] = {}
    for signal in signals + node_lanes:
        for position, ch in enumerate(signal["node"]):
            if ch != ".":
                nodes.setdefault(
                    ch, {"signal": signal["name"], "cycle": position * signal["period"]}
                )

    edges: list[dict[str, Any]] = []
    raw_edges = source.get("edge", [])
    if raw_edges is None:
        raw_edges = []
    if not isinstance(raw_edges, list):
        _fail("'edge' must be a list of strings")
    if len(raw_edges) > MAX_EDGES:
        _fail(f"more than {MAX_EDGES} edges")
    for index, raw in enumerate(raw_edges):
        if not isinstance(raw, str):
            _fail(f"edge {index}: expected a string")
        match = EDGE_RE.match(raw.strip())
        if not match:
            _fail(f"edge {index}: malformed edge {raw[:60]!r}")
        source_id, shape, target_id, edge_label = match.groups()
        edges.append(
            {
                "from": source_id,
                "to": target_id,
                "shape": shape,
                "label": _text(edge_label or "", f"edge {index} label").strip(),
                "from_at": nodes.get(source_id),
                "to_at": nodes.get(target_id),
            }
        )

    head = source.get("head") if isinstance(source.get("head"), dict) else {}
    foot = source.get("foot") if isinstance(source.get("foot"), dict) else {}
    for key in source:
        if key not in {"signal", "edge", "head", "foot", "config"}:
            discarded[key] = discarded.get(key, 0) + 1
    if isinstance(config, dict):
        for key in config:
            if key != "hscale":
                discarded[f"config.{key}"] = discarded.get(f"config.{key}", 0) + 1

    arrows = len(edges)
    return {
        "source": label,
        "kind": "timing",
        "title": _text(head.get("text"), "head.text"),
        "footer": _text(foot.get("text"), "foot.text"),
        "head_tick": head.get("tick") if isinstance(head.get("tick"), (int, float)) else None,
        "hscale": hscale,
        "cycles": cycles,
        "signals": signals,
        "groups": groups,
        "spacers": spacers,
        "edges": edges,
        "discarded": discarded,
        "budget": {
            "signals": len(signals),
            "over_signals": len(signals) > RECOMMENDED_SIGNALS,
            "cycles": cycles,
            "over_cycles": cycles > RECOMMENDED_CYCLES,
            "arrows": arrows,
            "over_arrows": arrows > RECOMMENDED_ARROWS,
        },
    }


# --------------------------------------------------------------------------
# Digest
# --------------------------------------------------------------------------


def _escape_markdown(text: str) -> str:
    encoded = html.escape(text, quote=False)
    return re.sub(r"([\\`*{}\[\]()#+\-.!_|>])", r"\\\1", encoded)


_TABLE_LINE_BREAK = re.compile("\r\n|[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]")


def _escape_table(text: str) -> str:
    return _escape_markdown(_TABLE_LINE_BREAK.sub(" ⏎ ", text))


def _short(value: str, limit: int = 14) -> str:
    return value if len(value) <= limit else value[: limit - 1] + "…"


def _cell(state: str) -> str:
    if state.startswith("="):
        return "=" + _escape_table(_short(state[1:]))
    return state


def digest(ir: dict[str, Any], max_rows: int) -> str:
    signals = ir["signals"]
    budget = ir["budget"]
    kinds = {"clock": 0, "1-bit": 0, "bus": 0}
    for signal in signals:
        kinds[signal["kind"]] += 1
    out = [f"# WaveDrom IR — {_escape_markdown(ir['source'])}", ""]
    out.append("- source layout: none (WaveDrom is layout-free); kind: timing")
    out.append(f"- title: {_escape_table(ir['title']) or '—'}")
    out.append(
        f"- signals: {len(signals)} (clock {kinds['clock']}, 1-bit {kinds['1-bit']}, "
        f"bus {kinds['bus']}); spacers: {ir['spacers']}"
    )
    groups = ", ".join(
        f"{_escape_table(group['path'])} ({group['signals']})" for group in ir["groups"]
    )
    out.append(f"- groups: {groups or '—'}")
    hscale = f"; hscale {ir['hscale']}" if ir["hscale"] else ""
    out.append(f"- cycles: {ir['cycles']}{hscale}")
    out.append(f"- edges (causality arrows): {len(ir['edges'])}")
    out.append("- type candidates: Timing")
    out.append(
        f"- budget: signals {'OVER' if budget['over_signals'] else 'ok'} "
        f"(max {RECOMMENDED_SIGNALS}), cycles {'OVER' if budget['over_cycles'] else 'ok'} "
        f"(max {RECOMMENDED_CYCLES}), arrows {'OVER' if budget['over_arrows'] else 'ok'} "
        f"(max {RECOMMENDED_ARROWS})"
    )
    gaps = sum(signal["notes"]["gaps"] for signal in signals)
    missing = sum(signal["notes"]["missing_data"] for signal in signals)
    unused = sum(signal["notes"]["unused_data"] for signal in signals)
    leading = sum(signal["notes"]["leading_extend"] for signal in signals)
    phased = [signal["name"] for signal in signals if signal["phase"]]
    periodic = [signal["name"] for signal in signals if signal["period"] != 1]
    notes = []
    if gaps:
        notes.append(f"{gaps} gap mark(s) '|' (time break; draw a break marker)")
    if missing:
        notes.append(f"{missing} bus segment(s) with no data value")
    if unused:
        notes.append(f"{unused} data value(s) never used by a wave")
    if leading:
        notes.append(f"{leading} leading '.' read as X")
    if periodic:
        notes.append("period ≠ 1: " + ", ".join(_escape_table(n) for n in periodic))
    if phased:
        notes.append("phase shift: " + ", ".join(_escape_table(n) for n in phased))
    if notes:
        out.append("- notes: " + "; ".join(notes))
    if ir["discarded"]:
        dropped = ", ".join(
            f"{_escape_table(key)} ×{count}" for key, count in sorted(ir["discarded"].items())
        )
        out.append(f"- discarded (styling/config/unknown keys): {dropped}")

    out.extend(["", "## Signals", ""])
    out.append("| # | group | name | kind | period | phase | wave |")
    out.append("|---|---|---|---|---|---|---|")
    for signal in signals[:max_rows]:
        out.append(
            f"| {signal['index']} | {_escape_table(signal['group']) or '—'} | "
            f"{_escape_table(signal['name']) or '—'} | {signal['kind']} | "
            f"{signal['period']} | {signal['phase']:g} | {_escape_table(signal['wave'])} |"
        )
    if len(signals) > max_rows:
        out.append(f"| … | {len(signals) - max_rows} more | | | | | |")

    columns = min(ir["cycles"], RECOMMENDED_CYCLES * 2)
    out.extend(["", "## Per-cycle states", "", f"States: {STATE_HELP}.", ""])
    out.append("| signal | " + " | ".join(str(c) for c in range(columns)) + " |")
    out.append("|---|" + "---|" * columns)
    for signal in signals[:max_rows]:
        cells = [
            _cell(signal["states"][c]) if c < len(signal["states"]) else ""
            for c in range(columns)
        ]
        out.append(f"| {_escape_table(signal['name']) or '—'} | " + " | ".join(cells) + " |")
    if ir["cycles"] > columns:
        out.append(f"\n(cycles {columns}–{ir['cycles'] - 1} not shown; the source is OVER budget)")

    out.extend(["", "## Bus values", ""])
    rows = [
        (signal["name"], segment)
        for signal in signals
        for segment in signal["segments"]
    ]
    if rows:
        out.append("| signal | start cycle | cycles | value |")
        out.append("|---|---|---|---|")
        for name, segment in rows[:max_rows]:
            out.append(
                f"| {_escape_table(name) or '—'} | {segment['start']} | "
                f"{segment['cycles']} | {_escape_table(segment['value']) or '—'} |"
            )
        if len(rows) > max_rows:
            out.append(f"| … | {len(rows) - max_rows} more | | |")
    else:
        out.append("—")

    out.extend(["", "## Edges", ""])
    if ir["edges"]:
        out.append("| from | to | shape | label |")
        out.append("|---|---|---|---|")

        def where(node_id: str, at: dict[str, Any] | None) -> str:
            if at is None:
                return f"{_escape_table(node_id)} (no node)"
            return f"{_escape_table(at['signal']) or '—'} @ cycle {at['cycle']}"

        for edge in ir["edges"][:max_rows]:
            out.append(
                f"| {where(edge['from'], edge['from_at'])} | {where(edge['to'], edge['to_at'])} | "
                f"{_escape_table(edge['shape'])} | {_escape_table(edge['label']) or '—'} |"
            )
        if len(ir["edges"]) > max_rows:
            out.append(f"| … | {len(ir['edges']) - max_rows} more | | |")
    else:
        out.append("—")
    return "\n".join(out) + "\n"


def to_json(ir: dict[str, Any]) -> str:
    return json.dumps(ir, ensure_ascii=False, indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    try:
        return _run(argv)
    except ExtractError as error:
        print(f"wavedrom_extract: {error}", file=sys.stderr)
        raise SystemExit(2) from None


def _run(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file", help="WaveDrom source (.json or .json5)")
    parser.add_argument("--json", action="store_true", help="emit the full IR as JSON")
    parser.add_argument(
        "--max-rows",
        type=int,
        default=40,
        help="rows per table in the Markdown digest (default 40)",
    )
    parser.add_argument("--out", help="write to this path instead of stdout")
    args = parser.parse_args(argv)
    if args.max_rows < 1:
        _fail("--max-rows must be at least 1")

    path = Path(args.file)
    if not path.is_file():
        _fail(f"{path}: no such file")
    if path.suffix.casefold() not in SUFFIXES:
        _fail(f"{path.name}: not a WaveDrom JSON file (.json or .json5)")
    ir = build_ir(parse_source(_read_bounded(path)), path.name)
    output = to_json(ir) if args.json else digest(ir, args.max_rows)
    if args.out:
        try:
            Path(args.out).write_text(output, encoding="utf-8")
        except OSError as error:
            _fail(f"cannot write {args.out}: {error}")
        print(f"wrote {args.out} ({len(output)} bytes)")
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    _configure_stdout_utf8()
    raise SystemExit(main())
