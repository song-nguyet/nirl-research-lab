"""Mathematics audit (V2 name). Alias over audit.mathematical_audit + core engine."""
from audit.mathematical_audit.checker import (boundary_sweep, check_identity,
                                              gram_preservation,
                                              numerical_stability)
from core.mathematical_engine import (fit_complexity, propagate_error_linear,
                                      propagate_error_mc, verify_formula)

__all__ = ["boundary_sweep", "check_identity", "gram_preservation",
           "numerical_stability", "fit_complexity", "propagate_error_linear",
           "propagate_error_mc", "verify_formula"]
