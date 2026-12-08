"""Minimal OpenRouter client for the background company brief (standard library only).

    python scripts/llm_client.py --status          # is a key set? which model would be used?
    python scripts/llm_client.py --models          # list the free models OpenRouter offers now

Rules (tests/test_guards.py):
- this file and fetch_source.py are the only scripts that open network connections;
- it talks ONLY to config/llm.yaml → base_url, whose host must be openrouter.ai;
- the API key comes from the OPENROUTER_API_KEY environment variable or the project's .env file. It is sent only in
  the Authorization header to openrouter.ai, and it is never printed, logged or written to a run folder.
What is sent: the brief prompt, the company name/sector, and (once the run has documents) a few pages of their
public text. Nothing else. The model never extracts evidence, scores or explains options: the AI assistant does that.
"""
import argparse
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import yaml

import common as C

ENV_FILE = C.ROOT / ".env"
KEY_RX = re.compile(r"^sk-or-[A-Za-z0-9_-]{20,200}$")


class LLMError(Exception):
    """A call that could not be completed. `.kind` is one of: no_key, auth, rate_limit, quota, network, bad_reply."""

    def __init__(self, kind: str, msg: str):
        super().__init__(msg)
        self.kind = kind


def config() -> dict:
    cfg = yaml.safe_load((C.CONFIG / "llm.yaml").read_text())
    host = urllib.parse.urlparse(cfg["base_url"]).hostname
    if urllib.parse.urlparse(cfg["base_url"]).scheme != "https" or host != cfg["allowed_host"] or host != "openrouter.ai":
        raise LLMError("bad_config", f"config/llm.yaml base_url must be https://openrouter.ai/…, got {cfg['base_url']}")
    return cfg


def load_key() -> str | None:
    k = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not k and ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            if line.strip().startswith("OPENROUTER_API_KEY="):
                k = line.split("=", 1)[1].strip().strip('"').strip("'")
    return k or None


def save_key(key: str) -> None:
    """Write the key to <project>/.env (mode 600). Validates the shape; never echoes it."""
    key = (key or "").strip()
    if not KEY_RX.match(key):
        raise LLMError("bad_key", "That does not look like an OpenRouter key (it starts with sk-or-).")
    lines = [l for l in (ENV_FILE.read_text().splitlines() if ENV_FILE.exists() else [])
             if not l.strip().startswith("OPENROUTER_API_KEY=")]
    ENV_FILE.write_text("\n".join(lines + [f"OPENROUTER_API_KEY={key}"]) + "\n")
    os.chmod(ENV_FILE, 0o600)


def key_hint() -> str:
    k = load_key()
    return f"set (…{k[-4:]})" if k else "not set"


def _url(path: str) -> str:
    cfg = config()
    u = cfg["base_url"].rstrip("/") + path
    assert urllib.parse.urlparse(u).hostname == "openrouter.ai"
    return u


def _http(method: str, path: str, body: dict | None = None, key: str | None = None, timeout: float = 60) -> dict:
    """The single place a request leaves this machine. Tests replace it with a fake (monkeypatch llm_client._http)."""
    headers = {"Content-Type": "application/json", "X-Title": "DigiFit (local prototype)"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(_url(path), data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read().decode("utf-8", "replace")).get("error", {})
        except (ValueError, AttributeError):
            detail = {}
        msg = (detail.get("message") if isinstance(detail, dict) else str(detail)) or e.reason
        retry_after = e.headers.get("Retry-After") if e.headers else None
        if e.code == 401:
            raise LLMError("auth", "OpenRouter refused the key (401). Check OPENROUTER_API_KEY in .env.")
        if e.code == 402:
            raise LLMError("quota", f"OpenRouter: no credit for this model (402): {msg}")
        if e.code == 429:
            err = LLMError("rate_limit", f"OpenRouter rate limit (429): {msg}")
            err.retry_after = float(retry_after) if retry_after and retry_after.replace(".", "", 1).isdigit() else None
            raise err
        if e.code in (408, 500, 502, 503, 504):
            raise LLMError("network", f"OpenRouter HTTP {e.code}: {msg}")
        raise LLMError("bad_reply", f"OpenRouter HTTP {e.code}: {msg}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise LLMError("network", f"could not reach openrouter.ai: {getattr(e, 'reason', e)}")


def free_models() -> list[dict]:
    """Free text models offered now (no key needed). Sorted by context length, largest first.
    Only ids ending in ":free" count (a price of 0 alone also matches paid previews and "stealth" models), and only
    models that read and write text (not image, audio or music models)."""
    data = _http("GET", "/models", timeout=30).get("data", [])
    out = []
    for m in data:
        arch = m.get("architecture") or {}
        text_io = "text" in (arch.get("input_modalities") or ["text"]) and "text" in (arch.get("output_modalities") or ["text"])
        if str(m.get("id", "")).endswith(":free") and text_io:
            out.append({"id": m["id"], "context": int(m.get("context_length") or 0), "name": m.get("name", ""),
                        "json_mode": "response_format" in (m.get("supported_parameters") or [])})
    return sorted(out, key=lambda m: -m["context"])


_picked: dict = {}


def pick_model() -> str:
    cfg = config()
    if cfg["model"] != "auto-free":
        return cfg["model"]
    if "id" not in _picked:
        free = free_models()
        if not free:
            raise LLMError("quota", "OpenRouter lists no free models right now; set an exact model in config/llm.yaml")
        chosen = next((m for p in cfg.get("prefer", []) for m in free if p in m["id"]), free[0])
        _picked["id"] = chosen["id"]
    return _picked["id"]


def pick_models(n: int = 3) -> list[str]:
    """Primary model plus free fallbacks (OpenRouter tries them in order when one is overloaded or rate-limited).
    With an exact model in config/llm.yaml, only that model is used."""
    cfg = config()
    if cfg["model"] != "auto-free":
        return [cfg["model"]]
    if "list" not in _picked:
        free = free_models()
        ordered = [m["id"] for p in cfg.get("prefer", []) for m in free if p in m["id"]]
        ordered += [m["id"] for m in free if m["id"] not in ordered and m["context"] >= 100_000]
        _picked["list"] = list(dict.fromkeys(ordered))
    return _picked["list"][:n] or [pick_model()]


_last_call = [0.0]


def chat(messages: list[dict], model: str | None = None, json_mode: bool = True, on_wait=None,
         fallbacks: list[str] | None = None) -> dict:
    """Returns {"text", "model", "usage"} ("model" = the model that actually answered). `fallbacks`: other models
    OpenRouter may use if `model` is overloaded. Retries 429 and 5xx with backoff from config; never more than `retries` times."""
    cfg = config()
    key = load_key()
    if not key:
        raise LLMError("no_key", "No OpenRouter key: put OPENROUTER_API_KEY=sk-or-… in the project's .env file.")
    model = model or pick_model()
    body = {"model": model, "messages": messages, "temperature": cfg["temperature"], "max_tokens": cfg["max_output_tokens"]}
    if fallbacks:
        body["models"] = list(dict.fromkeys([model] + list(fallbacks)))[:3]
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    waits = list(cfg["backoff_s"])
    for attempt in range(cfg["retries"] + 1):
        gap = cfg["min_seconds_between_calls"] - (time.time() - _last_call[0])
        if gap > 0:
            time.sleep(gap)
        _last_call[0] = time.time()
        try:
            r = _http("POST", "/chat/completions", body, key=key, timeout=cfg["timeout_s"])
        except LLMError as e:
            if e.kind == "bad_reply" and json_mode and "response_format" in body:
                body.pop("response_format")          # some free models reject JSON mode; the prompt still asks for JSON
                continue
            if e.kind not in ("rate_limit", "network") or attempt >= cfg["retries"]:
                raise
            wait = getattr(e, "retry_after", None) or waits[min(attempt, len(waits) - 1)]
            if on_wait:
                on_wait(f"{e} — waiting {int(wait)} s (attempt {attempt + 1} of {cfg['retries']})")
            time.sleep(wait)
            continue
        if r.get("error"):
            raise LLMError("bad_reply", f"OpenRouter error: {r['error']}")
        try:
            text = r["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            raise LLMError("bad_reply", "OpenRouter reply had no message content")
        return {"text": text, "model": r.get("model") or model, "usage": r.get("usage") or {}}
    raise LLMError("rate_limit", "OpenRouter kept refusing; try again later")


def parse_json(text: str):
    """Model output → JSON. Accepts ```json fences and leading/trailing chatter; raises LLMError('bad_reply')."""
    t = (text or "").strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    pairs = sorted((("{", "}"), ("[", "]")), key=lambda oc: t.find(oc[0]) if t.find(oc[0]) != -1 else len(t))
    for opener, closer in pairs:                     # the outermost bracket comes first
        i, j = t.find(opener), t.rfind(closer)
        if i != -1 and j > i:
            try:
                return json.loads(t[i:j + 1])
            except json.JSONDecodeError:
                pass
    raise LLMError("bad_reply", "the model did not return valid JSON")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--models", action="store_true")
    a = ap.parse_args()
    if a.models:
        for m in free_models():
            print(f"  {m['id']:<60} context {m['context']:>7,}")
        return
    print(f"OpenRouter key: {key_hint()} · model setting: {config()['model']}")


if __name__ == "__main__":
    main()
