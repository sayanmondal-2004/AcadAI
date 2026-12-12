import os
import logging
import requests
from threading import local

logger = logging.getLogger(__name__)
AI_PROVIDER = os.getenv("AI_PROVIDER", "ollama").lower()
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b")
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
    pass

def build_messages(prompt, system_prompt="", history=None):
    return [{"role":"system", "content":system_prompt.strip() or CONCISE_INSTRUCTION}, *(history or []), {"role":"user", "content":prompt}]

def generate_with_ollama(prompt, system_prompt="", max_tokens=1200, *, json_mode=False, history=None, model=None):
    import ollama
    kwargs = {"format":"json"} if json_mode else {}
    try:
        response = ollama.Client(timeout=45 if json_mode else 180).chat(model=model or OLLAMA_MODEL, messages=build_messages(prompt, system_prompt, history), options={"temperature":0.2,"num_predict":max_tokens, **({"num_ctx":8192} if json_mode or history else {})}, **kwargs)
        content = response["message"]["content"]
    except Exception as exc:
        raise AIError("Ollama request failed: " + type(exc).__name__) from None
    if not content or not content.strip():
        raise AIError("Ollama returned empty content")
    return content.strip()

def generate_with_openrouter(prompt, system_prompt="", max_tokens=1200, *, json_mode=False, history=None, model=None, structured=True):
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise AIError("OPENROUTER_API_KEY is missing")
    model = model or OPENROUTER_MODEL
    payload = {"model":model,"messages":build_messages(prompt,system_prompt,history),"temperature":0.2,"max_tokens":max_tokens}
    if json_mode and structured:
        payload["response_format"] = {"type":"json_object"}
        payload["reasoning"] = {"enabled":False}
    try:
        response = _http_session().post(OPENROUTER_URL, headers={"Authorization":f"Bearer {key}","Content-Type":"application/json","HTTP-Referer":"https://acad-ai.vercel.app","X-Title":"AcadAI"}, json=payload, timeout=(5,45 if json_mode else 180))
        if not response.ok:
            raise AIError(f"OpenRouter HTTP {response.status_code}")
        data = response.json()
        choice = (data.get("choices") or [{}])[0]
        content = (choice.get("message") or {}).get("content")
        if isinstance(content,list):
            content = "".join(p.get("text", "") for p in content if isinstance(p,dict) and isinstance(p.get("text"),str))
        logger.info("OpenRouter model=%s finish=%s completion_tokens=%s", data.get("model"), choice.get("finish_reason"), (data.get("usage") or {}).get("completion_tokens"))
        if not isinstance(content,str) or not content.strip():
            raise AIError("OpenRouter empty content; finish=" + str(choice.get("finish_reason")))
        return content.strip()
    except (requests.RequestException, ValueError, TypeError, AttributeError) as exc:
        raise AIError("OpenRouter request failed: " + type(exc).__name__) from None

def generate_ai_response(prompt, system_prompt="", max_tokens=1200, *, json_mode=False, attempt=0, history=None):
    if AI_PROVIDER == "ollama":
        model = (os.getenv("OLLAMA_FALLBACK_MODEL") or OLLAMA_MODEL) if attempt else OLLAMA_MODEL
        return generate_with_ollama(prompt,system_prompt,max_tokens,json_mode=json_mode,history=history,model=model)
    if AI_PROVIDER == "openrouter":
        model = (os.getenv("OPENROUTER_FALLBACK_MODEL") or OPENROUTER_MODEL) if attempt else OPENROUTER_MODEL
        return generate_with_openrouter(prompt,system_prompt,max_tokens,json_mode=json_mode,history=history,model=model,structured=not attempt)
    raise AIError("Unsupported AI_PROVIDER")
