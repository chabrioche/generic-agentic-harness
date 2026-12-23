"""Survey the pages of a PDF, and find the page of each passage you quote from it.

Usage:
    python3 pdf_pages.py report.pdf                                  # which pages to look at
    python3 pdf_pages.py report.pdf "1 254 300,50 €" "ninety days"   # on which pages is each text
    python3 pdf_pages.py report.pdf --file quotes.txt                # one text per line

The survey names the pages that hold no text (a scan) and those with a large image: what is in the
image, such as the figures of a chart, is not in the extracted text.

A quote is found whatever its line breaks, its spaces, the hyphens at the end of lines, its capitals
and its kind of quotation marks. Every other character has to be the same: a quote that is not found
was misread, reworded, or comes from an image.

Exits 0 when every quote was found, 1 when one was not, 2 on an error.
"""

import argparse
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

FEW_WORDS = 5
LARGE_IMAGE = 6  # square inches
SAME = str.maketrans({"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u2010": "-", "\u2011": "-", "\u00ad": ""})


def run(*command):
    done = subprocess.run(command, capture_output=True, timeout=300)
    if done.returncode:
        raise ValueError(done.stderr.decode("utf-8", "replace").strip() or f"{command[0]} failed")
    return done.stdout.decode("utf-8", "replace")


def texts(pdf, *options):
    return run("pdftotext", *options, "-enc", "UTF-8", "--", str(pdf), "-").split("\f")[:-1]


def flat(text):
    """The text without spaces, so that neither the line breaks nor the kind of space matter."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text.translate(SAME))).casefold()


def spaced(text):
    """The text with single spaces, to tell "1 12" from "112"."""
    return " ".join(unicodedata.normalize("NFKC", text.translate(SAME)).split()).casefold()


def edges(quote):
    """The quote as a pattern: any space between its words, and no letter or digit cut at its ends."""
    words = [re.escape(w) for w in spaced(quote).split()]
    before = r"(?<!\w)" if re.match(r"\w", words[0]) else ""
    after = r"(?!\w)" if re.search(r"\w$", quote.strip()) else ""
    return re.compile(before + r"\s".join(words) + after)


def find(quote, pages):
    """(pages that hold the quote, pages that hold it only without its spaces)"""
    pattern, glued = edges(quote), re.escape(flat(quote))
    glued = re.compile((r"(?<!\d)" if quote.strip()[0].isdigit() else "") + glued + (r"(?!\d)" if quote.strip()[-1].isdigit() else ""))
    exact, loose = [], []
    for number, versions in enumerate(pages, 1):
        if any(pattern.search(spaced(v)) or pattern.search(spaced(re.sub(r"-\n\s*", "", v))) for v in versions):
            exact.append(number)
        elif any(glued.search(flat(v)) for v in versions):
            loose.append(number)
    return exact, loose


def survey(pdf, pages):
    large = {}
    for line in run("pdfimages", "-list", "--", str(pdf)).splitlines()[2:]:
        cells = line.split()
        if len(cells) < 14 or cells[2] != "image" or not cells[12].isdigit() or not cells[13].isdigit():
            continue
        if int(cells[12]) and int(cells[13]) and int(cells[3]) / int(cells[12]) * int(cells[4]) / int(cells[13]) >= LARGE_IMAGE:
            large[int(cells[0])] = True
    empty = [n for n, versions in enumerate(pages, 1) if len(versions[0].split()) < FEW_WORDS]
    listed = lambda numbers: ", ".join(map(str, numbers))
    print(f"{len(pages)} page(s), {sum(len(v[0].split()) for v in pages)} words")
    if empty:
        print(f"- almost no text (scan, image or empty page): {listed(empty)}. Look at them, or use OCR")
    images = [n for n in sorted(large) if n not in empty]
    if images:
        print(f"- large image, whose content is not in the text: {listed(images)}. Look at them")
    if not empty and not images:
        print("- every page has text, and none has a large image")


def main():
    parser = argparse.ArgumentParser(description="Survey the pages of a PDF, or find the pages of quotes.")
    parser.add_argument("pdf", type=Path)
    parser.add_argument("quotes", nargs="*")
    parser.add_argument("--file", type=Path, help="text file with one quote per line")
    args = parser.parse_args()
    try:
        quotes = args.quotes + (args.file.read_text(encoding="utf-8").splitlines() if args.file else [])
        quotes = [q for q in quotes if q.strip()]
        pages = list(zip(texts(args.pdf), texts(args.pdf, "-layout")))  # reading order, then lines as printed
        if not quotes:
            survey(args.pdf, pages)
            return 0
        missing = 0
        for quote in quotes:
            exact, loose = find(quote, pages)
            if exact:
                print(f'page {", ".join(map(str, exact))}: "{quote}"')
            elif loose:
                print(f'page {", ".join(map(str, loose))}: "{quote}" (with other spaces: check it on the page)')
            else:
                missing += 1
                print(f'NOT FOUND: "{quote}"')
        return 1 if missing else 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
