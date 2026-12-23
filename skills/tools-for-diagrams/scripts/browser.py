"""Find an installed Chrome or Chromium and drive it without Playwright.

Fallback for export_png.py and export_pdf.py: they use Playwright for Python when it is installed
with its browser, and this module otherwise. Nothing is ever installed or downloaded.
"""

from __future__ import annotations

import html
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile

import export_svg

TIMEOUT_S = 60
COMMANDS = (
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome",
    "microsoft-edge", "microsoft-edge-stable", "msedge",
)
KNOWN_PATHS = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
)
NOT_FOUND = (
    "no browser to render with: neither Playwright for Python with its Chromium, nor an installed "
    "Chrome, Chromium or Edge. Set CHROME_PATH to a browser binary, or install one yourself; "
    "this skill never installs anything. The SVG export needs no browser."
)


class BrowserError(Exception):
    """The export cannot be done; the message is written for the user."""


def find_browser() -> str | None:
    """Path of a Chromium-based browser: CHROME_PATH, then PATH, then the usual install folders."""
    override = os.environ.get("CHROME_PATH")
    if override:
        if not pathlib.Path(override).is_file():
            raise BrowserError(f"CHROME_PATH does not name a file: {override}")
        return override
    for name in COMMANDS:
        found = shutil.which(name)
        if found:
            return found
    return next((path for path in KNOWN_PATHS if pathlib.Path(path).is_file()), None)


def _run(arguments: list[str], page: str, out: pathlib.Path) -> None:
    browser = find_browser()
    if browser is None:
        raise BrowserError(NOT_FOUND)
    with tempfile.TemporaryDirectory(prefix="diagram-export-") as folder:
        source = pathlib.Path(folder) / "page.html"
        source.write_text(page, encoding="utf-8")
        result = pathlib.Path(folder) / f"result{out.suffix or '.bin'}"
        command = [
            browser, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
            "--disable-background-networking", "--disable-component-update",
            f"--user-data-dir={folder}/profile",
        ]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            command.append("--no-sandbox")  # Chrome refuses to start as root otherwise
        command += [argument.replace("{out}", str(result)) for argument in arguments]
        command.append(source.as_uri())
        try:
            done = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired as exc:
            raise BrowserError(f"{browser} did not finish within {TIMEOUT_S} s") from exc
        except OSError as exc:
            raise BrowserError(f"cannot start {browser}: {exc}") from exc
        if not result.is_file() or not result.stat().st_size:
            detail = done.stderr.strip().splitlines()[-1:] or ["no message"]
            raise BrowserError(f"{browser} wrote no file (exit {done.returncode}): {detail[0]}")
        out.write_bytes(result.read_bytes())


def _standalone(src: pathlib.Path) -> tuple[str, float, float, str]:
    """The diagram as SVG markup, its viewBox size, and the page background."""
    try:
        source = src.read_text(encoding="utf-8")
        svg = export_svg.export_svg_document(source, src, system_fonts=True)
    except (OSError, ValueError, RecursionError) as exc:
        raise BrowserError(f"cannot extract the diagram from {src}: {exc}") from exc
    svg = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", svg)
    box = re.search(r"<svg\b[^>]*\bviewBox\s*=\s*[\"']([^\"']+)[\"']", svg)
    values = [float(v) for v in re.split(r"[\s,]+", box.group(1).strip())] if box else []
    if len(values) != 4 or values[2] <= 0 or values[3] <= 0:
        raise BrowserError("the export needs a viewBox with a positive width and height")
    paper = re.search(r"--color-paper\s*:\s*([^;}]+)", source)
    return svg, values[2], values[3], paper.group(1).split("/*")[0].strip() if paper else "#ffffff"


def _page(svg: str, width: str, height: str, css: str) -> str:
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
        f"html,body{{margin:0;padding:0}}{css}"
        f"body>svg{{display:block;width:{width}!important;height:{height}!important;"
        "min-width:0!important;max-width:none!important}"
        f"</style></head><body>{svg}</body></html>"
    )


def png(src: pathlib.Path, out: pathlib.Path, scale: float) -> None:
    svg, width, height, _paper = _standalone(src)
    page = _page(svg, f"{width:g}px", f"{height:g}px", "html,body{background:transparent;overflow:hidden}")
    _run(
        [
            "--screenshot={out}", f"--window-size={round(width)},{round(height)}",
            f"--force-device-scale-factor={scale:g}", "--default-background-color=00000000",
        ],
        page, out,
    )
    header = out.read_bytes()[:24]
    size = struct.unpack(">II", header[16:24])
    wanted = (round(width * scale), round(height * scale))
    if any(abs(a - b) > 1 for a, b in zip(size, wanted)):
        out.unlink()
        raise BrowserError(f"the browser captured {size[0]}x{size[1]} px instead of {wanted[0]}x{wanted[1]}")


def pdf(src: pathlib.Path, out: pathlib.Path, sheet: tuple[str, str] | None, margin_mm: float) -> None:
    svg, width, height, paper = _standalone(src)
    if sheet is None:
        page_w, page_h, scale = width, height, 1.0
    else:
        page_w, page_h = (float(side.removesuffix("in")) * 96 for side in sheet)
        margin = 2 * margin_mm / 25.4 * 96
        scale = min((page_w - margin) / width, (page_h - margin) / height)
    css = (
        f"@page{{size:{page_w:g}px {page_h:g}px;margin:0}}"
        f"html,body{{background:{html.escape(paper)};-webkit-print-color-adjust:exact}}"
        f"body{{width:{page_w:g}px;height:{page_h - 1:g}px;overflow:hidden;"
        "display:flex;align-items:center;justify-content:center}"
    )
    page = _page(svg, f"{width * scale:g}px", f"{height * scale:g}px", css)
    _run(["--print-to-pdf={out}", "--no-pdf-header-footer"], page, out)


def load_playwright():
    """Playwright's sync API when it is installed, else None."""
    try:
        from playwright import sync_api
    except ImportError:
        return None
    return sync_api


def launch(playwright):
    """Start Playwright's Chromium, or the installed browser when Playwright has none of its own."""
    try:
        return playwright.chromium.launch()
    except Exception as exc:  # Playwright raises its own Error type for a missing binary
        installed = find_browser()
        if installed is None:
            raise BrowserError(NOT_FOUND) from exc
        print(f"note: Playwright has no usable browser; using {installed}", file=sys.stderr)
        return playwright.chromium.launch(executable_path=installed)
