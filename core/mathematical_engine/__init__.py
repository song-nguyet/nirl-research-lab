"""Mathematical engine (NIRL V2): numeric/symbolic-lite formula verification."""
from .engine import (boundary_sweep, check_identity, fit_complexity,
                     jacobian_fd, lipschitz_estimate, measure_complexity,
                     numerical_stability, propagate_error_linear,
                     propagate_error_mc, verify_formula)

__all__ = ["boundary_sweep", "check_identity", "fit_complexity", "jacobian_fd",
           "lipschitz_estimate", "measure_complexity", "numerical_stability",
           "propagate_error_linear", "propagate_error_mc", "verify_formula"]
