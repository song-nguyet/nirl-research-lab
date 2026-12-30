"""Model adapter hub: one interface over cloud and local model providers.

Rules enforced here:
- Credentials are read from environment variables at call time and are never
  stored on the adapter, logged, or returned. Only presence (bool) is exposed.
- Cloud adapters do NOT call the network from this module: without a key they
  report NOT_RUN; with a key they still report NOT_RUN unless the caller
  explicitly passes allow_network=True (cost/consent gate). No prices are
  invented: cost tracking uses caller-supplied rates, default None = unknown.
- The llama.cpp adapter really runs a local binary+GGUF when given paths.
"""
from __future__ import annotations

import os
import re
import subprocess
import time
from dataclasses import dataclass, field


class NotRunError(RuntimeError):
    """Raised when a generation was honestly not executed."""


@dataclass
class CapabilityProfile:
    provider: str
    kind: str  # "cloud" | "local"
    env_key: str | None  # env var NAME only, never a value
    chat: bool = True
    embeddings: bool = False
    tool_use: bool = False
    vision: bool = False
    max_context_tokens: int | None = None  # None = model-dependent/unknown
    notes: str = ""


PROFILES: dict[str, CapabilityProfile] = {
    "openai": CapabilityProfile("openai", "cloud", "OPENAI_API_KEY",
                                embeddings=True, tool_use=True, vision=True),
    "anthropic": CapabilityProfile("anthropic", "cloud", "ANTHROPIC_API_KEY",
                                   tool_use=True, vision=True),
    "google": CapabilityProfile("google", "cloud", "GOOGLE_API_KEY",
                                embeddings=True, tool_use=True, vision=True),
    "deepseek": CapabilityProfile("deepseek", "cloud", "DEEPSEEK_API_KEY",
                                  tool_use=True),
    "qwen": CapabilityProfile("qwen", "cloud", "DASHSCOPE_API_KEY",
                              embeddings=True, tool_use=True, vision=True,
                              notes="Alibaba DashScope; also runnable locally via llama.cpp/Ollama"),
    "llama": CapabilityProfile("llama", "local", None,
                               notes="Meta Llama weights via local runtime (llama.cpp/Ollama/vLLM)"),
    "mistral": CapabilityProfile("mistral", "cloud", "MISTRAL_API_KEY",
                                 embeddings=True, tool_use=True),
    "gemma": CapabilityProfile("gemma", "local", None,
                               notes="Google Gemma weights via local runtime"),
    "ollama": CapabilityProfile("ollama", "local", None, embeddings=True,
                                notes="Local server, default http://127.0.0.1:11434"),
    "llama.cpp": CapabilityProfile("llama.cpp", "local", None, embeddings=True,
                                   notes="Local GGUF binary; executed for real by LlamaCppAdapter"),
    "vllm": CapabilityProfile("vllm", "local", None, embeddings=True, tool_use=True,
                              notes="Local OpenAI-compatible server"),
    "hf-transformers": CapabilityProfile("hf-transformers", "local", "HF_TOKEN",
                                         embeddings=True,
                                         notes="Local weights; token only for gated downloads"),
}


@dataclass
class CostTracker:
    """Accumulates usage; cost computed only from caller-supplied rates."""

    input_rate_per_1k: float | None = None
    output_rate_per_1k: float | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0

    def record(self, input_tokens: int, output_tokens: int) -> None:
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.calls += 1

    def summary(self) -> dict:
        cost = None
        if self.input_rate_per_1k is not None and self.output_rate_per_1k is not None:
            cost = (self.input_tokens / 1000 * self.input_rate_per_1k
                    + self.output_tokens / 1000 * self.output_rate_per_1k)
        return {"calls": self.calls, "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "estimated_cost": cost,
                "rates_known": cost is not None}


class RateLimiter:
    """Token bucket; also parses Retry-After style backoff values."""

    def __init__(self, requests_per_minute: float = 60.0):
        self.capacity = max(1.0, requests_per_minute)
        self.tokens = self.capacity
        self.refill_per_s = requests_per_minute / 60.0
        self._last = time.monotonic()

    def acquire(self) -> dict:
        now = time.monotonic()
        self.tokens = min(self.capacity,
                          self.tokens + (now - self._last) * self.refill_per_s)
        self._last = now
        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return {"allowed": True, "wait_s": 0.0}
        return {"allowed": False,
                "wait_s": (1.0 - self.tokens) / self.refill_per_s}

    @staticmethod
    def backoff_s(attempt: int, retry_after: str | None = None,
                  base: float = 1.0, cap: float = 60.0) -> float:
        if retry_after:
            try:
                return min(float(retry_after), cap)
            except ValueError:
                pass
        return min(base * (2 ** attempt), cap)


@dataclass
class ModelAdapter:
    provider: str
    model: str
    model_version: str | None = None  # pinned version/date string if known
    api_version: str | None = None
    cost: CostTracker = field(default_factory=CostTracker)
    limiter: RateLimiter = field(default_factory=RateLimiter)

    @property
    def profile(self) -> CapabilityProfile:
        return PROFILES[self.provider]

    def credential_present(self) -> bool:
        key = self.profile.env_key
        return bool(key and os.environ.get(key))

    def status(self) -> dict:
        return {"provider": self.provider, "model": self.model,
                "model_version": self.model_version,
                "api_version": self.api_version,
                "kind": self.profile.kind,
                "env_key_name": self.profile.env_key,
                "credential_present": self.credential_present(),
                "cost": self.cost.summary()}

    def generate(self, prompt: str, max_tokens: int = 64,
                 allow_network: bool = False) -> dict:
        """Cloud/local-server adapters: honest NOT_RUN, never a fabricated reply."""
        if self.profile.kind == "cloud" and not self.credential_present():
            raise NotRunError(
                f"{self.provider}: no credential in env "
                f"{self.profile.env_key}; NOT_RUN")
        if not allow_network:
            raise NotRunError(
                f"{self.provider}: network calls disabled by caller gate; NOT_RUN")
        raise NotRunError(
            f"{self.provider}: network transport not implemented in NIRL hub; "
            "use the provider SDK behind this interface; NOT_RUN")


_TIMING_RE = re.compile(r"(?<!prompt )eval time\s*=\s*([\d.]+) ms /\s*(\d+) (?:tokens|runs)"
                        r".*?([\d.]+) tokens per second", re.S)
_PROMPT_RE = re.compile(r"prompt eval time\s*=\s*([\d.]+) ms /\s*(\d+) tokens"
                        r".*?([\d.]+) tokens per second", re.S)


class LlamaCppAdapter(ModelAdapter):
    """Real local generation via a llama.cpp completion binary + GGUF model."""

    def __init__(self, model_path: str, binary: str, model: str | None = None,
                 threads: int = 4, context: int = 512):
        super().__init__(provider="llama.cpp",
                         model=model or os.path.basename(model_path))
        self.model_path = model_path
        self.binary = binary
        self.threads = threads
        self.context = context

    def available(self) -> dict:
        return {"binary_exists": os.path.isfile(self.binary),
                "model_exists": os.path.isfile(self.model_path),
                "model_size_bytes": (os.path.getsize(self.model_path)
                                     if os.path.isfile(self.model_path) else None)}

    def generate(self, prompt: str, max_tokens: int = 32,
                 timeout_s: float = 90.0, allow_network: bool = False) -> dict:
        avail = self.available()
        if not (avail["binary_exists"] and avail["model_exists"]):
            raise NotRunError(f"llama.cpp binary/model missing: {avail}; NOT_RUN")
        argv = [self.binary, "-m", self.model_path, "-p", prompt,
                "-n", str(max_tokens), "-c", str(self.context),
                "-t", str(self.threads), "--temp", "0", "--no-warmup",
                "--no-display-prompt"]
        t0 = time.time()
        try:
            proc = subprocess.run(argv, capture_output=True, text=True,
                                  timeout=timeout_s, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired as exc:
            partial = (exc.stdout or b"")
            if isinstance(partial, bytes):
                partial = partial.decode("utf-8", "replace")
            return {"status": "INCONCLUSIVE", "reason": f"timeout after {timeout_s}s",
                    "wall_s": time.time() - t0, "partial_output": partial[-500:],
                    "provider": self.provider, "model": self.model}
        wall = time.time() - t0
        gen = _TIMING_RE.search(proc.stderr)
        pre = _PROMPT_RE.search(proc.stderr)
        self.cost.record(int(pre.group(2)) if pre else 0,
                         int(gen.group(2)) if gen else 0)
        return {
            "status": "PASS" if proc.returncode == 0 else "FAIL",
            "returncode": proc.returncode, "wall_s": wall,
            "output": proc.stdout.strip()[-1000:],
            "prompt_tokens_per_s": float(pre.group(3)) if pre else None,
            "generation_tokens_per_s": float(gen.group(3)) if gen else None,
            "generated_tokens": int(gen.group(2)) if gen else None,
            "provider": self.provider, "model": self.model,
            "stderr_tail": proc.stderr.strip()[-500:],
        }


def registry_status() -> dict:
    """Presence-only status for every provider; no credential values, no calls."""
    return {name: {"kind": p.kind, "env_key_name": p.env_key,
                   "credential_present": bool(p.env_key and os.environ.get(p.env_key)),
                   "chat": p.chat, "embeddings": p.embeddings,
                   "tool_use": p.tool_use, "vision": p.vision,
                   "notes": p.notes}
            for name, p in PROFILES.items()}
