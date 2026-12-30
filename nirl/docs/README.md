# NIRL v3.1 worker-C modules

See `docs/V31-IMPLEMENTATION-REPORT.md` and `docs/V31-ACCEPTANCE.md`.
Quick start:

```python
from nirl.evidence_portal import PublicEvidencePortal
print(PublicEvidencePortal().summary())   # real claims + ledger, read-only

from nirl.api import create_app
app = create_app(api_token="...")          # section-17 groups, OpenAPI at /docs
```

PC/Android integration text: `nirl.integrations.PC_INTEGRATION` /
`ANDROID_INTEGRATION`. Android physical-device test: NOT_RUN.
