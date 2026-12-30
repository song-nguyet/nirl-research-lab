"""Phase 3-4 benchmarks (NIRL V2): 8 repositories, independent reimplementations."""
from .runner import run_all
from .suites_math import (run_category_topos, run_koopman,
                          run_quantum_fisher, run_sheaf)
from .suites_phys import (run_ads_cft, run_axiom, run_pocket_lab,
                          run_yang_mills_rg)

__all__ = ["run_all", "run_sheaf", "run_category_topos", "run_koopman",
           "run_quantum_fisher", "run_axiom", "run_yang_mills_rg",
           "run_ads_cft", "run_pocket_lab"]
