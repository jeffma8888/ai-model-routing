"""A pytest plugin that moves `z` (DESIGN 4.3 v1.715, row CI36).

Loaded only by tests/test_moved_z_gate.py, as ``-p moved_z`` in a pytest of its own. It replaces
`NormalDist` in model_routing.stats (the `z` of `wilson_lower_bound`) and in model_routing.promotion
(the `z` of `promote`'s paired lower limit) with one whose `inv_cdf` is the real one times
``1 + REL``, so every bound, and every value divided by one, moves in its last bits as a platform's
last bit of `z` moves them (4.3 v1.592), only further.
"""

from statistics import NormalDist

import model_routing.promotion as promotion_module
import model_routing.stats as stats_module

REL = 5e-14  # about 440 ulps of z at 0.975, so every bound moves; v1.714's 2e-13 turns a 12th decimal (4.3 v1.715)


class MovedZ:
    """Stands in for `NormalDist`, its `inv_cdf` the real one times ``1 + REL``."""

    def __call__(self):
        return self

    def inv_cdf(self, p):
        return NormalDist().inv_cdf(p) * (1 + REL)


def pytest_configure(config):
    stats_module.NormalDist = MovedZ()
    promotion_module.NormalDist = MovedZ()


def pytest_terminal_summary(terminalreporter):
    moved, real = stats_module.NormalDist().inv_cdf(0.975), NormalDist().inv_cdf(0.975)
    terminalreporter.write_line(f"moved z: {moved!r} for {real!r}")
