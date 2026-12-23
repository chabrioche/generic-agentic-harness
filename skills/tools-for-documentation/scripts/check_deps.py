"""List the tools a document format needs: present, missing, and how to install them.

Usage: python check_deps.py [docx] [pptx] [xlsx] [pdf]     # no argument: all formats

A tool whose purpose ends with "only" serves one kind of task: the others work without it.

Installs nothing. Exits 0 if every tool that most tasks need is present, 1 if one is missing, 2 on a
wrong argument. Node packages are looked up from the current directory, then in Node's global folders:
run this from the folder that will hold your script.
"""

import importlib.util
import shutil
import subprocess
import sys

from office.soffice import soffice_folder

# kind, name, what it is for, install name (when it differs)
SOFFICE = ("command", "soffice", "render, convert, recalculate", "libreoffice")
PDFTOPPM = ("command", "pdftoppm", "turn pages into images", "poppler-utils (apt) or poppler (brew)")
DEFUSEDXML = ("python", "defusedxml", "scripts of this skill", None)
LXML = ("python", "lxml", "validate.py", None)
PILLOW = ("python", "PIL", "images", "pillow")

FORMATS = {
    "docx": [
        ("node", "docx", "create a document only", None),
        ("command", "pandoc", "read a document, fill a template", "pandoc"),
        DEFUSEDXML, LXML, SOFFICE, PDFTOPPM,
    ],
    "pptx": [
        ("node", "pptxgenjs", "create a deck only", None),
        ("node", "react-icons", "icons only", None),
        ("node", "react", "icons only", None),
        ("node", "react-dom", "icons only", None),
        ("node", "sharp", "icons only", None),
        ("python", "pptx", "read a deck", "python-pptx"),
        DEFUSEDXML, LXML, PILLOW, SOFFICE, PDFTOPPM,
    ],
    "xlsx": [
        ("python", "openpyxl", "create and edit workbooks", None),
        ("python", "pandas", "bulk data", None),
        ("command", "markitdown", "quick look at a sheet", "pip:markitdown[xlsx]"),
        DEFUSEDXML, LXML, SOFFICE,
    ],
    "pdf": [
        ("python", "pypdf", "pages, forms, passwords", None),
        ("python", "pdfplumber", "text and tables", None),
        ("python", "pypdfium2", "convert_pdf_to_images.py", None),
        ("python", "reportlab", "create a PDF only", None),
        ("python", "cryptography", "AES passwords only", None),
        PILLOW,
        ("command", "pdftotext", "read text", "poppler-utils (apt) or poppler (brew)"),
        PDFTOPPM,
        ("command", "qpdf", "command-line page work and repair only", "qpdf"),
        ("command", "tesseract", "OCR only", "tesseract-ocr (apt) or tesseract (brew)"),
    ],
}


def is_present(kind, name):
    if kind == "command":
        return shutil.which(name) is not None or (name == "soffice" and soffice_folder() is not None)
    if kind == "python":
        return importlib.util.find_spec(name) is not None
    if shutil.which("node") is None:
        return False
    # Resolved as a script of the current directory would; some packages hide package.json.
    code = "require('module').createRequire(process.cwd() + '/x.js').resolve(process.argv[1])"
    return subprocess.run(["node", "-e", code, name], capture_output=True).returncode == 0


def install_hint(kind, name, install):
    if install and install.startswith("pip:"):
        return f'pip install "{install[4:]}"'
    if kind == "python":
        return f"pip install {install or name}"
    if kind == "node":
        return f"npm install {install or name}"
    return f"system package {install or name}"


def main(argv):
    if any(a in ("-h", "--help") for a in argv):
        print(__doc__.strip())
        return 0
    formats = argv or list(FORMATS)
    unknown = [f for f in formats if f not in FORMATS]
    if unknown:
        print(f"Unknown format: {', '.join(unknown)}. Choose from: {', '.join(FORMATS)}", file=sys.stderr)
        return 2

    missing, special = 0, 0
    if sys.version_info < (3, 10):
        missing += 1
        print(f"MISSING  Python 3.10 or later (this is {sys.version.split()[0]}): run the scripts with a newer one")
    for fmt in formats:
        print(f"{fmt}:")
        for kind, name, purpose, install in FORMATS[fmt]:
            if is_present(kind, name):
                print(f"  ok       {name} ({purpose})")
            else:
                if purpose.endswith(" only"):
                    special += 1
                else:
                    missing += 1
                print(f"  MISSING  {name} ({purpose}): {install_hint(kind, name, install)}")
    if special:
        print('\nA missing tool marked "only" matters for that task alone.')
    if missing or special:
        print("\nAsk the user before installing anything.")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
