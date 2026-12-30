FROM python:3.12-slim
WORKDIR /nirl
COPY pyproject.toml ./
RUN pip install --no-cache-dir numpy scipy fastapi "pydantic>=2" uvicorn pytest hypothesis httpx
COPY . .
# Sandbox defaults: no credentials inside, run as nobody
USER nobody
ENTRYPOINT ["python", "nirl.py"]
CMD ["ledger", "verify"]
