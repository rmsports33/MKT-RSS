"""Adaptador unico de provedores de modelo (Plano A multi-IA).

Groq, OpenRouter, DeepSeek e OpenAI expoem API compativel com
`/chat/completions`: muda base_url, chave e nome do modelo. Este modulo
concentra essa chamada para o motor aplicar DNA editorial, validadores e
orcamento por cima, registrando provedor, modelo, tokens, custo estimado e
hash do prompt em cada geracao.

Regras:
- chave so de variavel de ambiente, nunca do pacote nem do repositorio;
- provedor sem chave falha fechado (ProviderUnavailable), nunca PASS;
- fallback so entre provedores aprovados na configuracao, em ordem;
- transporte injetavel para testes sem rede (fake transport).
"""
from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field

DEFAULT_PROVIDERS = {
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "api_key_env": "GROQ_API_KEY",
        "default_model_env": "GROQ_MODEL",
        "default_model": "openai/gpt-oss-120b",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_env": "OPENROUTER_API_KEY",
        "default_model_env": "OPENROUTER_MODEL",
        "default_model": None,
    },
    "deepseek": {
        "base_url": "https://api.deepseek.com",
        "api_key_env": "DEEPSEEK_API_KEY",
        "default_model_env": "DEEPSEEK_MODEL",
        "default_model": "deepseek-flash",
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "api_key_env": "OPENAI_API_KEY",
        "default_model_env": "OPENAI_MODEL",
        "default_model": None,
    },
}


class ProviderUnavailable(RuntimeError):
    """Provedor sem chave/modelo ou erro de chamada: pendencia, nunca PASS."""


@dataclass
class LLMResult:
    provider: str
    model: str
    content: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    prompt_sha256: str = ""
    attempts: list = field(default_factory=list)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


def _prompt_hash(messages) -> str:
    canonical = json.dumps(messages, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _http_transport(url, payload, headers, timeout):
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # Nao registrar corpo da resposta: pode conter eco de prompt/segredo.
        raise ProviderUnavailable(f"HTTP {exc.code} do provedor") from None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ProviderUnavailable(f"falha de transporte: {type(exc).__name__}") from None


class LLMClient:
    """Cliente OpenAI-compativel com registro de provedores e fallback."""

    def __init__(self, providers=None, transport=None, environ=None, timeout=120):
        self._providers = providers or DEFAULT_PROVIDERS
        self._transport = transport or _http_transport
        self._environ = os.environ if environ is None else environ
        self._timeout = timeout

    def available(self, provider: str) -> bool:
        config = self._providers.get(provider)
        return bool(config and self._environ.get(config["api_key_env"]))

    def _resolve_model(self, provider, model):
        config = self._providers[provider]
        resolved = model or self._environ.get(config["default_model_env"]) or config["default_model"]
        if not resolved:
            raise ProviderUnavailable(
                f"modelo nao definido para {provider}: informe model ou {config['default_model_env']}"
            )
        return resolved

    def chat(self, provider, messages, model=None, temperature=0.4,
             max_tokens=None, response_json=False) -> LLMResult:
        if provider not in self._providers:
            raise ProviderUnavailable(f"provedor desconhecido: {provider}")
        config = self._providers[provider]
        api_key = self._environ.get(config["api_key_env"])
        if not api_key:
            raise ProviderUnavailable(
                f"{config['api_key_env']} ausente: provedor {provider} indisponivel"
            )
        resolved_model = self._resolve_model(provider, model)
        payload = {
            "model": resolved_model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens:
            payload["max_tokens"] = int(max_tokens)
        if response_json:
            payload["response_format"] = {"type": "json_object"}
        url = config["base_url"].rstrip("/") + "/chat/completions"
        data = self._transport(
            url, payload, {"Authorization": f"Bearer {api_key}"}, self._timeout
        )
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ProviderUnavailable(f"resposta inesperada de {provider}") from None
        if not isinstance(content, str) or not content.strip():
            raise ProviderUnavailable(f"resposta vazia de {provider}")
        usage = data.get("usage") or {}
        return LLMResult(
            provider=provider,
            model=data.get("model") or resolved_model,
            content=content,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            prompt_sha256=_prompt_hash(messages),
            attempts=[provider],
        )

    def chat_with_fallback(self, providers, messages, **kwargs) -> LLMResult:
        """Tenta os provedores aprovados em ordem; registra as tentativas."""
        attempts = []
        last_error = None
        for provider in providers:
            attempts.append(provider)
            try:
                result = self.chat(provider, messages, **kwargs)
                result.attempts = attempts
                return result
            except ProviderUnavailable as exc:
                last_error = exc
        raise ProviderUnavailable(
            f"todos os provedores falharam ({', '.join(attempts)}): {last_error}"
        )
