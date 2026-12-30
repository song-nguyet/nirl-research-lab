"""Scientific-claims audit (V2 name). Alias over audit.scientific_audit."""
from audit.scientific_audit.claims import (STATUSES, V2_FIELDS, Claim,
                                           ClaimRegistry)

__all__ = ["STATUSES", "V2_FIELDS", "Claim", "ClaimRegistry"]
