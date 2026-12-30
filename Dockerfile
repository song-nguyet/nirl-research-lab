# NIRL V2 image: backend API + dashboard + worker + CLI (one image, compose picks command).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    NIRL_HOST=0.0.0.0 NIRL_PORT=8765
WORKDIR /nirl

# Dependencies first for layer caching. Floors = versions verified in the lab
# venv; ranges let pip pick patched releases (pip-audit flagged starlette
# 0.41.3 PYSEC-2026-* under the old exact fastapi pin, 2026-12-30).
RUN pip install --no-cache-dir \
      "numpy>=1.26.4,<3" "scipy>=1.11.4,<2" "fastapi>=0.115.6,<1" \
      "pydantic>=2.10.4,<3" "uvicorn>=0.34.0,<1" "plotly>=5.15.0,<7" \
      "httpx>=0.28.1,<1" "pyyaml>=6.0.2,<7"

COPY . .
# Never bake secrets into the image: no .env, no signing seed, no keystores.
RUN rm -f .env evidence/ledger/signing_seed.hex android/build/debug.keystore \
    && useradd --system --home /nirl --shell /usr/sbin/nologin nirl \
    && mkdir -p evidence/ledger reports \
    && chown -R nirl:nirl /nirl
USER nirl

EXPOSE 8765 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('NIRL_PORT','8765')+'/healthz', timeout=4)" || exit 1

ENTRYPOINT ["python", "nirl.py"]
CMD ["ledger", "verify"]
