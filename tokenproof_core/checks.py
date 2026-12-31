"""Deterministic rule checks that run before any AI judge."""
import json
import re


def check_rules(output: str, reference: str, rules: dict) -> list[str]:
    """Return the list of failed rules. Empty means all passed."""
    failures = []
    if not output.strip():
        failures.append("empty output")
    if rules.get("valid_json"):
        try:
            json.loads(strip_fence(output))
        except ValueError:
            failures.append("not valid JSON")
    for needle in rules.get("must_include", []):
        if needle.lower() not in output.lower():
            failures.append(f"missing: {needle}")
    for needle in rules.get("must_not_include", []):
        if needle.lower() in output.lower():
            failures.append(f"forbidden: {needle}")
    if rules.get("same_numbers") and numbers(output) != numbers(reference):
        failures.append("numbers differ from the original output")
    return failures


def wrong_fields(output: str, expected: str) -> list[str]:
    """For a JSON object answer, the fields that differ. Empty for plain-text answers."""
    try:
        want = json.loads(expected)
    except ValueError:
        return []
    if not isinstance(want, dict):
        return []
    try:
        got = json.loads(strip_fence(output))
    except ValueError:
        return ["not valid JSON"]
    if not isinstance(got, dict):
        return ["not a JSON object"]
    return sorted(k for k in want.keys() | got.keys() if k not in want or k not in got or not same(got[k], want[k]))


def same(a, b) -> bool:
    """Strict on types: "499" is not 499 and 1 is not true."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    return type(a) is type(b) and a == b


def is_correct(output: str, expected: str) -> bool:
    """JSON objects are compared field by field. Other answers must match exactly,
    ignoring case, surrounding quotes or asterisks and a final period.
    """
    if expected.lstrip().startswith("{"):
        try:
            json.loads(expected)
        except ValueError:
            pass
        else:
            return not wrong_fields(output, expected)
    def clean(text: str) -> str:
        return text.strip().strip("\"'*`").rstrip(".").strip("\"'*`").casefold()

    return clean(output) == clean(expected)


def strip_fence(text: str) -> str:
    match = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", text, re.DOTALL)
    return match.group(1) if match else text


def numbers(text: str) -> list[str]:
    return sorted(n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text))
