"""Two-range planning diagnostic only. No image reader or store output."""

from fractions import Fraction


def envelope(near_tape, near_target, far_tape, far_target, *, edge_px):
    """Pixel-only sensitivity in mm for a 1600 mm vertical reference.

    Assume rectified level views, fixed intrinsics and orientation, parallel
    verticals and a fixed depth offset. For span H at depth Z, 1/p = Z/(f H).
    Subtracting reciprocal spans across camera positions cancels constant
    offsets. Their ratio cancels the translation and focal length. Violating
    these assumptions can put the true length well outside this interval.
    """
    spans = near_tape, near_target, far_tape, far_target
    if type(edge_px) not in (int, float) or not 0 <= edge_px <= 65535:
        raise ValueError("Invalid edge perturbation")
    if not all(type(v) in (int, float) and 2 * edge_px < v <= 65535 for v in spans):
        raise ValueError("Unresolved span")
    error = 2 * Fraction(edge_px)

    def interval(near, far):
        n, f = Fraction(near), Fraction(far)
        if n - error <= f + error:
            raise ValueError("Overlapping range observations")
        return 1 / (f + error) - 1 / (n - error), 1 / (f - error) - 1 / (n + error)

    low, high = interval(near_tape, far_tape)
    denominator_low, denominator_high = interval(near_target, far_target)
    return float(1600 * low / denominator_high), float(1600 * high / denominator_low)
