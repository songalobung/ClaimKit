"""Read bounded JSON and validate it without echoing input in errors."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
MAX_JSON_BYTES = 256 * 1024


class CaseError(ValueError):
    """An error safe to display without including case contents."""


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CaseError("JSON contains a duplicate property.")
        result[key] = value
    return result


def _invalid_constant(_):
    raise CaseError("JSON contains a non-finite number.")


def read_json(path: Path):
    with path.open("rb") as stream:
        return parse_json(stream.read(MAX_JSON_BYTES + 1))


def parse_json(data):
    if len(data) > MAX_JSON_BYTES:
        raise CaseError("JSON exceeds the 256 KiB input limit.")
    try:
        return json.loads(
            data.decode("utf-8-sig"),
            object_pairs_hook=_unique_object,
            parse_constant=_invalid_constant,
        )
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        if isinstance(exc, CaseError):
            raise
        raise CaseError("Expected a valid UTF-8 JSON document.") from None


def validate(instance, name):
    schema = read_json(ROOT / "schemas" / f"{name}.schema.json")
    errors = Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(instance)
    error = next(errors, None)
    if error is not None:
        keyword = error.validator
        raise CaseError(f"The {name} document failed schema validation ({keyword}).")


def registry():
    data = read_json(ROOT / "references" / "registry.json")
    validate(data, "jurisdiction")
    return data


def write_new(path: Path, data: bytes):
    stream = path.open("xb")
    try:
        with stream:
            stream.write(data)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
