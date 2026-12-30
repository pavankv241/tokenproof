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


def is_correct(output: str, expected: str) -> bool:
    """Exact match, ignoring case, surrounding quotes or asterisks and a final period."""
    def clean(text: str) -> str:
        return text.strip().strip("\"'*`").rstrip(".").strip("\"'*`").casefold()

    return clean(output) == clean(expected)


def strip_fence(text: str) -> str:
    match = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", text, re.DOTALL)
    return match.group(1) if match else text


def numbers(text: str) -> list[str]:
    return sorted(n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text))
