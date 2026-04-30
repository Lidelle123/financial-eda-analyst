"""
Local LLM client — supports Ollama and LM Studio.
No external API keys required. Falls back gracefully if no local LLM is running.
"""

import requests


OLLAMA_BASE = "http://localhost:11434"
LM_STUDIO_BASE = "http://localhost:1234/v1"
DEFAULT_OLLAMA_MODEL = "llama3"
DEFAULT_LM_STUDIO_MODEL = "local-model"

_TIMEOUT_CHECK = 2
_TIMEOUT_GENERATE = 60


class LocalLLMClient:
    """
    Detects and uses the first available local LLM:
      1. Ollama  (localhost:11434)
      2. LM Studio (localhost:1234, OpenAI-compatible API)

    If neither is available, `is_available()` returns False and
    `generate()` returns None — callers should degrade gracefully.
    """

    def __init__(self, preferred_model: str | None = None):
        self._backend: str | None = None
        self._model: str | None = preferred_model
        self._detect_backend()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def is_available(self) -> bool:
        return self._backend is not None

    def backend_name(self) -> str:
        return self._backend or "none"

    def generate(self, prompt: str, model: str | None = None) -> str | None:
        """
        Send a prompt to the local LLM and return the response text.
        Returns None if no LLM is available or on any error.
        """
        target_model = model or self._model
        if self._backend == "ollama":
            return self._ollama_generate(prompt, target_model or DEFAULT_OLLAMA_MODEL)
        elif self._backend == "lm_studio":
            return self._lm_studio_generate(prompt, target_model or DEFAULT_LM_STUDIO_MODEL)
        return None

    # ------------------------------------------------------------------
    # Backend detection
    # ------------------------------------------------------------------

    def _detect_backend(self) -> None:
        if self._check_ollama():
            self._backend = "ollama"
            if not self._model:
                self._model = DEFAULT_OLLAMA_MODEL
        elif self._check_lm_studio():
            self._backend = "lm_studio"
            if not self._model:
                self._model = DEFAULT_LM_STUDIO_MODEL

    def _check_ollama(self) -> bool:
        try:
            r = requests.get(f"{OLLAMA_BASE}/api/tags", timeout=_TIMEOUT_CHECK)
            return r.status_code == 200
        except Exception:
            return False

    def _check_lm_studio(self) -> bool:
        try:
            r = requests.get(f"http://localhost:1234/v1/models", timeout=_TIMEOUT_CHECK)
            return r.status_code == 200
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Generation backends
    # ------------------------------------------------------------------

    def _ollama_generate(self, prompt: str, model: str) -> str | None:
        try:
            r = requests.post(
                f"{OLLAMA_BASE}/api/generate",
                json={"model": model, "prompt": prompt, "stream": False},
                timeout=_TIMEOUT_GENERATE,
            )
            r.raise_for_status()
            return r.json().get("response", "").strip()
        except Exception as e:
            return f"[Ollama error: {e}]"

    def _lm_studio_generate(self, prompt: str, model: str) -> str | None:
        try:
            from openai import OpenAI

            client = OpenAI(base_url=LM_STUDIO_BASE, api_key="lm-studio")
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
                max_tokens=800,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            return f"[LM Studio error: {e}]"
