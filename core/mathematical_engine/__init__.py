"""Mathematical engine: V2 numeric checks + V3 symbolic/Lean layer."""
from .engine import (boundary_sweep, check_identity, fit_complexity,
                     jacobian_fd, lipschitz_estimate, measure_complexity,
                     numerical_stability, propagate_error_linear,
                     propagate_error_mc, verify_formula)
from .lean_backend import check_lean_proof, lean_capabilities
from .symbolic import (capabilities, classify_result, counterexample_search,
                       differentiate, high_precision_eval, integrate,
                       series_expand, verify_identity_symbolic)

__all__ = ["boundary_sweep", "capabilities", "check_identity",
           "check_lean_proof", "classify_result", "counterexample_search",
           "differentiate", "fit_complexity", "high_precision_eval",
           "integrate", "jacobian_fd", "lean_capabilities",
           "lipschitz_estimate", "measure_complexity", "numerical_stability",
           "propagate_error_linear", "propagate_error_mc", "series_expand",
           "verify_formula", "verify_identity_symbolic"]
