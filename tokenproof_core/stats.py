"""Statistics and cost/energy maths. Pure functions, no network."""
import math

Z95 = 1.959963984540054


def wilson_lower(passes: int, total: int, z: float = Z95) -> float:
    """Lower bound of the Wilson score interval for a pass rate."""
    if total <= 0:
        return 0.0
    p = passes / total
    z2 = z * z
    centre = p + z2 / (2 * total)
    half = z * math.sqrt(p * (1 - p) / total + z2 / (4 * total * total))
    return max(0.0, (centre - half) / (1 + z2 / total))


def wilson_upper(passes: int, total: int, z: float = Z95) -> float:
    if total <= 0:
        return 1.0
    return 1.0 - wilson_lower(total - passes, total, z)


def verdict(passes: int, total: int, required: float) -> str:
    """approve: confidently above the bar; reject: confidently below it."""
    if total and wilson_lower(passes, total) >= required:
        return "approve"
    if total and wilson_upper(passes, total) < required:
        return "reject"
    return "need_more_data"


def paired_difference(better: int, worse: int, total: int) -> tuple[float, float]:
    """Conservative interval for accuracy(new) - accuracy(old) on the same cases.

    better: only the new prompt was right. worse: only the old prompt was right.
    Built from the Wilson bounds of those two proportions.
    """
    lower = wilson_lower(better, total) - wilson_upper(worse, total)
    upper = wilson_upper(better, total) - wilson_lower(worse, total)
    return lower, upper


def non_inferiority(better: int, worse: int, total: int, margin: float) -> str:
    """Is the new prompt worse than the old one by less than margin?"""
    lower, upper = paired_difference(better, worse, total)
    if total and lower > -margin:
        return "approve"
    if total and upper < -margin:
        return "reject"
    return "need_more_data"


def conformal_upper(values: list[int], coverage: float = 0.9) -> int | None:
    """Split-conformal upper limit for the next value.

    Assumes past and future outputs are exchangeable. Returns None when there
    are too few samples to support the requested coverage.
    """
    n = len(values)
    rank = math.ceil((n + 1) * coverage)
    if n == 0 or rank > n:
        return None
    return sorted(values)[rank - 1]


def cost_usd(input_tokens: float, output_tokens: float, in_price: float, out_price: float) -> float:
    """Prices are USD per million tokens."""
    return (input_tokens * in_price + output_tokens * out_price) / 1_000_000


def energy_joules(input_tokens: float, output_tokens: float, j_in: float, j_out: float) -> float:
    """Linear model E = n_in * e_in + n_out * e_out. Coefficients are assumptions."""
    return input_tokens * j_in + output_tokens * j_out


def break_even_calls(spent_usd: float, saving_per_call_usd: float) -> int | None:
    if saving_per_call_usd <= 0:
        return None
    return math.ceil(spent_usd / saving_per_call_usd - 1e-9)
