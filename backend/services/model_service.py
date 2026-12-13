import os
import logging
import requests
from threading import local, BoundedSemaphore
from backend.services.rate_limit import provider_limit, setting
from fastapi import HTTPException
from contextlib import contextmanager

_slots = {p: BoundedSemaphore(setting(p.upper()+"_CONCURRENT", 2)) for p in ("gemini", "openrouter")}

@contextmanager
def provider_slot(provider):
    slot = _slots[provider]
    if not slot.acquire(blocking=False):
        raise HTTPException(429, "AI service busy. Try again shortly.", headers={"Retry-After":"5"})
    try:
        provider_limit(provider)
        yield
    finally:
        slot.release()


logger = logging.getLogger(__name__)
AI_PROVIDER = os.getenv("AI_PROVIDER", "openrouter").strip().lower()
CHATBOT_PROVIDER = os.getenv("CHATBOT_PROVIDER", AI_PROVIDER).strip().lower()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
CONCISE_INSTRUCTION = "Answer directly and helpfully. Do not invent personal data."

_http = local()

def _http_session():
    # Each worker thread owns its session; no shared mutable request headers.
    if not hasattr(_http, 'session'):
        _http.session = requests.Session()
    return _http.session

class AIError(RuntimeError):
    def __init__(self, message, *, retryable=True):
        super().__init__(message)
        self.retryable = retryable

def build_messages(prompt, system_prompt="", history=None):
    return [{"role":"system", "content":system_prompt.strip() or CONCISE_INSTRUCTION}, *(history or []), {"role":"user", "content":prompt}]

def generate_with_openrouter(prompt, system_prompt="", max_tokens=1200, *, json_mode=False, history=None, model=None, structured=True):
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise AIError("OPENROUTER_API_KEY is missing", retryable=False)
    model = model or OPENROUTER_MODEL
    payload = {"model":model,"messages":build_messages(prompt,system_prompt,history),"temperature":0.2,"max_tokens":max_tokens}
    if json_mode and structured:
        payload["response_format"] = {"type":"json_object"}
        payload["reasoning"] = {"enabled":False}
    try:
        with provider_slot("openrouter"):
            response = _http_session().post(OPENROUTER_URL, headers={"Authorization":f"Bearer {key}","Content-Type":"application/json","HTTP-Referer":"https://acad-ai.vercel.app","X-Title":"AcadAI"}, json=payload, timeout=(5,45 if json_mode else 180))
        if not response.ok:
            raise AIError(f"OpenRouter HTTP {response.status_code}", retryable=response.status_code in (408, 429, 500, 502, 503, 504))
        data = response.json()
        choice = (data.get("choices") or [{}])[0]
        content = (choice.get("message") or {}).get("content")
        if choice.get("finish_reason") == "content_filter":
            raise AIError("OpenRouter response blocked", retryable=False)
        if isinstance(content,list):
            content = "".join(p.get("text", "") for p in content if isinstance(p,dict) and isinstance(p.get("text"),str))
        logger.info("OpenRouter model=%s finish=%s completion_tokens=%s", data.get("model"), choice.get("finish_reason"), (data.get("usage") or {}).get("completion_tokens"))
        if not isinstance(content,str) or not content.strip():
            raise AIError("OpenRouter empty content; finish=" + str(choice.get("finish_reason")) if choice.get("finish_reason") in ("stop", "length", "content_filter", "error") else "OpenRouter empty content")
        return content.strip()
    except (requests.RequestException, ValueError, TypeError, AttributeError) as exc:
        raise AIError("OpenRouter request failed: " + type(exc).__name__) from None

def generate_with_gemini(prompt, system_prompt="", max_tokens=1200, *, json_mode=False, history=None, model=None):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise AIError("GEMINI_API_KEY is missing", retryable=False)
    payload = {"model": model or GEMINI_MODEL, "messages": build_messages(prompt, system_prompt, history), "temperature": 0.2, "max_tokens": max_tokens}
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    try:
        with provider_slot("gemini"):
            response = _http_session().post(GEMINI_URL, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"}, json=payload, timeout=(5, 45 if json_mode else 60))
        if not response.ok:
            raise AIError(f"Gemini HTTP {response.status_code}", retryable=response.status_code in (408, 429, 500, 502, 503, 504))
        data = response.json()
        choice = (data.get("choices") or [{}])[0]
        content = (choice.get("message") or {}).get("content")
        if choice.get("finish_reason") == "content_filter":
            raise AIError("Gemini response blocked", retryable=False)
        if not isinstance(content, str) or not content.strip():
            raise AIError("Gemini empty content")
        return content.strip()
    except (requests.RequestException, ValueError, TypeError, AttributeError, IndexError) as exc:
        raise AIError("Gemini request failed: " + type(exc).__name__) from None


def generate_ai_response(prompt, system_prompt="", max_tokens=1200, *, json_mode=False, attempt=0, history=None, chatbot=False):
    provider = CHATBOT_PROVIDER if chatbot else AI_PROVIDER
    kwargs = dict(json_mode=json_mode, history=history)
    if provider == "gemini":
        try:
            return generate_with_gemini(prompt, system_prompt, max_tokens, **kwargs)
        except AIError as exc:
            logger.warning("Gemini generation failed: %s", exc)
            if not chatbot or not exc.retryable or not os.getenv("OPENROUTER_API_KEY"):
                raise
            logger.info("Chatbot switching to OpenRouter")
            return generate_with_openrouter(prompt, system_prompt, max_tokens, **kwargs)
    if provider == "openrouter":
        model = (os.getenv("OPENROUTER_FALLBACK_MODEL") or OPENROUTER_MODEL) if attempt else OPENROUTER_MODEL
        return generate_with_openrouter(prompt, system_prompt, max_tokens, **kwargs, model=model, structured=not attempt)
    raise AIError("Unsupported AI provider", retryable=False)
