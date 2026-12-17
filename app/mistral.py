"""Cliente mínimo da API da Mistral (só biblioteca padrão)."""
import base64
import json
import os
import urllib.error
import urllib.request
import uuid

from gemini import GeminiError as AIError

BASE = os.environ.get("RAPOSA_MISTRAL_BASE", "https://api.mistral.ai/v1")


def _open(key, path, data=None, ctype="application/json", timeout=30):
    req = urllib.request.Request(BASE + path, data=data, headers={
        "Authorization": "Bearer " + key, "Content-Type": ctype})
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        if e.code == 401:
            raise AIError("Essa API key da Mistral não é válida. Confira se copiou ela inteira.")
        if e.code == 429:
            raise AIError("Limite de uso da Mistral atingido. Espere um pouco ou troque de modelo.\n" + raw[:250])
        if e.code in (500, 502, 503):
            raise AIError("A Mistral está fora do ar ou sobrecarregada. Tente de novo em instantes.")
        raise AIError(f"Erro {e.code} da Mistral: {raw[:400]}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise AIError(f"Não consegui conectar à Mistral. Verifique a internet.\n({getattr(e, 'reason', e)})")


def list_models(key):
    with _open(key, "/models") as r:
        data = json.load(r)
    items = data.get("data", []) if isinstance(data, dict) else data
    out, seen = [], set()
    for m in items:
        mid = m.get("id")
        if not mid or mid in seen or not m.get("capabilities", {}).get("completion_chat"):
            continue
        seen.add(mid)
        out.append((mid, mid + ("  · vê imagens" if m["capabilities"].get("vision") else "")))
    if not out:
        raise AIError("A key é válida, mas não tem nenhum modelo de chat liberado.")
    return sorted(out, key=lambda x: (not x[0].endswith("-latest"), "small" not in x[0], x[0]))


def test_model(key, model):
    body = {"model": model, "max_tokens": 8, "messages": [{"role": "user", "content": "Responda só: ok"}]}
    with _open(key, "/chat/completions", json.dumps(body).encode(), timeout=60) as r:
        json.load(r)


def _transcribe(key, part):
    b = uuid.uuid4().hex
    head = (f'--{b}\r\nContent-Disposition: form-data; name="model"\r\n\r\nvoxtral-mini-latest\r\n'
            f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="voz.wav"\r\n'
            f'Content-Type: audio/wav\r\n\r\n').encode()
    body = head + base64.b64decode(part["data"]) + f"\r\n--{b}--\r\n".encode()
    with _open(key, "/audio/transcriptions", body, f"multipart/form-data; boundary={b}", 90) as r:
        text = json.load(r).get("text", "").strip()
    if not text:
        raise AIError("Não consegui entender o áudio. Tente falar de novo.")
    return text


def _message(key, turn):
    if turn["role"] == "model":
        return {"role": "assistant", "content": "".join(p.get("text", "") for p in turn["parts"])}
    content = []
    for p in turn["parts"]:
        blob = p.get("inlineData")
        if not blob:
            content.append({"type": "text", "text": p.get("text", "")})
        elif blob["mimeType"].startswith("audio/"):
            content.append({"type": "text", "text": "(transcrição do áudio) " + _transcribe(key, blob)})
        else:
            content.append({"type": "image_url", "image_url": f"data:{blob['mimeType']};base64,{blob['data']}"})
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
                for c in json.loads(raw).get("choices", [])[:1]:
                    piece = c.get("delta", {}).get("content")
                    if isinstance(piece, list):   # modelos de raciocínio mandam blocos
                        piece = "".join(x.get("text", "") for x in piece if x.get("type") == "text")
                    if piece:
                        yield piece
        except (TimeoutError, OSError) as e:
            raise AIError(f"A conexão caiu no meio da resposta. ({e})")
