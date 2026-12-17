"""Cliente do FreeLLMAPI (proxy local compatível com a API da OpenAI)."""
import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid

from gemini import GeminiError as AIError

DEFAULT_URL = "http://localhost:3001/v1"
BASE = DEFAULT_URL


def normalize(url):
    url = (url or "").strip().rstrip("/") or DEFAULT_URL
    if "://" not in url:
        url = "http://" + url
    if not urllib.parse.urlparse(url).path:
        url += "/v1"
    return url


def _open(key, path, data=None, ctype="application/json", timeout=30):
    req = urllib.request.Request(BASE + path, data=data, headers={
        "Authorization": "Bearer " + key, "Content-Type": ctype})
    local = urllib.parse.urlparse(BASE).hostname in ("localhost", "127.0.0.1", "::1")
    opener = urllib.request.build_opener(*([urllib.request.ProxyHandler({})] if local else []))
    try:
        return opener.open(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        try:
            msg = json.loads(raw)["error"]["message"]
        except Exception:
            msg = raw[:300]
        if e.code in (401, 403):
            raise AIError("O FreeLLMAPI recusou essa key. Use a key unificada (começa com freellmapi-), "
                          "que aparece na página Keys do painel dele.")
        if e.code == 404:
            raise AIError(f"Não achei a API nesse endereço ({BASE}). Ele costuma terminar em /v1.\n{msg}")
        if e.code == 429:
            raise AIError("Todos os provedores disponíveis bateram no limite agora. Espere um pouco.\n" + msg)
        raise AIError(f"Erro {e.code} do FreeLLMAPI: {msg}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise AIError(f"Não consegui conectar em {BASE}\nO FreeLLMAPI está rodando?\n({getattr(e, 'reason', e)})")


def list_models(key):
    with _open(key, "/models") as r:
        try:
            data = json.load(r)
            items = data.get("data", []) if isinstance(data, dict) else data
            ids = [m["id"] for m in items if isinstance(m, dict) and m.get("id")]
        except ValueError:
            raise AIError(f"O endereço {BASE} respondeu, mas não parece ser a API do FreeLLMAPI.")
    out = [("auto", "Automático (ele escolhe)"), ("auto:fast", "Automático, o mais rápido"),
           ("auto:smart", "Automático, o mais inteligente")]
    seen = {i for i, _ in out}
    for mid in sorted(ids):
        if mid not in seen:
            seen.add(mid)
            out.append((mid, mid))
    return out


def test_model(key, model):
    body = {"model": model, "messages": [{"role": "user", "content": "Responda só: ok"}]}
    with _open(key, "/chat/completions", json.dumps(body).encode(), timeout=90) as r:
        json.load(r)


def _transcribe(key, blob):
    b = uuid.uuid4().hex
    head = (f'--{b}\r\nContent-Disposition: form-data; name="model"\r\n\r\nauto\r\n'
            f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="voz.wav"\r\n'
            f'Content-Type: audio/wav\r\n\r\n').encode()
    body = head + base64.b64decode(blob["data"]) + f"\r\n--{b}--\r\n".encode()
    with _open(key, "/audio/transcriptions", body, f"multipart/form-data; boundary={b}", 90) as r:
        text = json.load(r).get("text", "").strip()
    if not text:
        raise AIError("Não consegui entender o áudio. Tente falar de novo.")
    return text


def _message(key, turn):
    if turn["role"] == "model":
        return {"role": "assistant", "content": "".join(p.get("text", "") for p in turn["parts"])}
    content, image = [], False
    for p in turn["parts"]:
        blob = p.get("inlineData")
        if not blob:
            content.append({"type": "text", "text": p.get("text", "")})
        elif blob["mimeType"].startswith("audio/"):
            content.append({"type": "text", "text": "(transcrição do áudio) " + _transcribe(key, blob)})
        else:
            image = True
            content.append({"type": "image_url",
                            "image_url": {"url": f"data:{blob['mimeType']};base64,{blob['data']}"}})
    if not image:   # texto puro vai como string: nem todo provedor aceita lista
        return {"role": "user", "content": "\n".join(c["text"] for c in content)}
    return {"role": "user", "content": content}


def stream_chat(key, model, system, contents):
    body = {"model": model, "stream": True,
            "messages": [{"role": "system", "content": system}] + [_message(key, t) for t in contents]}
    with _open(key, "/chat/completions", json.dumps(body).encode(), timeout=120) as r:
        try:
            for line in r:
                if not line.startswith(b"data:"):
                    continue
                raw = line[5:].strip()
                if raw == b"[DONE]":
                    return
                d = json.loads(raw)
                if d.get("error"):
                    err = d["error"]
                    raise AIError(err.get("message", str(err)) if isinstance(err, dict) else str(err))
                for c in (d.get("choices") or [])[:1]:
                    piece = (c.get("delta") or {}).get("content")
                    if piece:
                        yield piece
        except (TimeoutError, OSError) as e:
            raise AIError(f"A conexão caiu no meio da resposta. ({e})")
