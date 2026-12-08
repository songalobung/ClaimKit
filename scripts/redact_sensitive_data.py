"""Create a local text copy for privacy review from plain text or a text-based PDF."""
import argparse
import re
import unicodedata
from pathlib import Path

from common import CaseError, write_new

MAX_BYTES = 10 * 1024 * 1024
MAX_TEXT = 500_000
MAX_PAGES = 50

PATTERNS = (
    (r"https?://\S+|www\.\S+", "[link removed]"),
    (r"\b[A-Z0-9.!#$%&'*+/=?^_{}|~-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", "[email removed]"),
    (
        r"\b(?:account(?:\s+(?:number|no\.?))?|acct|sort\s+code|routing(?:\s+number)?|"
        r"card\s+(?:number|no\.?)|IBAN|SSN|national\s+ID|passport(?:\s+number)?|"
        r"booking\s+(?:ref(?:erence)?|number)|PNR|M[- ]?PESA\s+(?:code|reference)|"
        r"OTP|PIN|CVV|CVC|password|passcode|api[-_ ]?key|access[-_ ]?token)"
        r"(?:[ \t]*[:=#][ \t]*|\s+(?=[A-Z0-9_-]*[0-9]))[^\r\n]+",
        "[sensitive field removed]",
    ),
    (r"\b(?:\d[ \t-]*){12,19}\d?\b", "[long number removed]"),
    (r"\b\d{3}-\d{2}-\d{4}\b", "[identifier removed]"),
    (
        r"(?<![\w-])(?:\+?\d{1,3}[ .-]?)?(?:\(\d{2,4}\)|\d{2,5})[ .-]\d{3,5}[ .-]\d{3,5}(?![\w-])"
        r"|(?<![\w-])\+?\d{10,11}(?![\w-])",
        "[phone or identifier removed]",
    ),
)


def redact(text):
    text = unicodedata.normalize("NFKC", text)
    text = "".join(char for char in text if unicodedata.category(char) not in {"Cc", "Cf"} or char in "\r\n\t")
    for pattern, replacement in PATTERNS:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    return text


def _pdf_text(data):
    try:
        import pymupdf
    except ImportError:
        raise CaseError("Install the optional PDF dependencies for text-based PDFs.") from None
    try:
        with pymupdf.open(stream=data, filetype="pdf") as document:
            if document.needs_pass or len(document) > MAX_PAGES:
                raise CaseError("PDF is encrypted or exceeds the 50-page input limit.")
            chunks = []
            total = 0
            for index, page in enumerate(document, 1):
                text = page.get_text().strip()
                total += len(text)
                if total > MAX_TEXT:
                    raise CaseError("Extracted content exceeds the text limit.")
                if text:
                    chunks.append(f"[Page {index}]\n{text}")
                else:
                    chunks.append(f"[Page {index}: no selectable text. Review the original locally.]")
            if total == 0:
                raise CaseError("PDF has no selectable text. Prepare a local manual transcription.")
            return "\n\n".join(chunks)
    except (pymupdf.FileDataError, RuntimeError):
        raise CaseError("Could not read selectable text from the PDF.") from None


def review_copy(path):
    suffix = path.suffix.lower()
    if suffix not in {".txt", ".pdf"}:
        raise CaseError("Use a UTF-8 .txt file or a PDF with selectable text.")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise CaseError("Source exceeds the 10 MiB input limit.")
    try:
        text = _pdf_text(data) if suffix == ".pdf" else data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CaseError("Text source must use UTF-8.") from None
    if len(text) > MAX_TEXT:
        raise CaseError("Source exceeds the text limit.")
    if not text.strip():
        raise CaseError("Source contains no text to review.")
    return "PRIVATE REVIEW COPY\nCheck manually for personal data and accuracy before sharing.\n\n" + redact(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", required=True, type=Path, help="New local .txt path")
    args = parser.parse_args()
    try:
        if args.out.suffix.lower() != ".txt":
            raise CaseError("Choose a .txt output path.")
        write_new(args.out, review_copy(args.source).encode("utf-8"))
    except FileExistsError:
        parser.exit(2, "Error: The output already exists. Choose a new path.\n")
    except OSError:
        parser.exit(2, "Error: Could not read the source or write the local review copy.\n")
    except CaseError as exc:
        parser.exit(2, f"Error: {exc}\n")
    print("Wrote a local text copy for manual privacy review.")


if __name__ == "__main__":
    main()
