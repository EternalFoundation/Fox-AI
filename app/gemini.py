"""Cliente mínimo da API do Gemini (só biblioteca padrão)."""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("RAPOSA_API_BASE", "https://generativelanguage.googleapis.com/v1beta")


class GeminiError(Exception):
    pass


def _open(key, path, body=None, timeout=30):
    req = urllib.request.Request(
        BASE + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"x-goog-api-key": key, "Content-Type": "application/json"},
    )
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        try:
            msg = json.loads(raw)["error"]["message"]
        except Exception:
            msg = raw[:300]
        low = msg.lower()
        if "api key not valid" in low or "api_key_invalid" in raw.lower() or e.code == 401:
            raise GeminiError("Essa API key não é válida. Confira se copiou ela inteira.")
        if "location is not supported" in low:
            raise GeminiError("O Gemini não está disponível na sua região com essa key.")
        if e.code == 403:
            raise GeminiError("Essa key não tem permissão para isso.\n" + msg)
        if e.code == 429:
            raise GeminiError("Limite de uso atingido nesse modelo. Espere um pouco ou escolha outro.\n" + msg[:250])
        if e.code == 404:
            raise GeminiError("Esse modelo não está disponível para a sua key. Escolha outro.\n" + msg)
        if e.code in (500, 503):
            raise GeminiError("O Gemini está sobrecarregado agora. Tente de novo em instantes.")
        raise GeminiError(f"Erro {e.code}: {msg}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise GeminiError(f"Não consegui conectar ao Gemini. Verifique a internet.\n({getattr(e, 'reason', e)})")


_SKIP = re.compile(r"embedding|aqa|tts|image|imagen|veo|live|audio|robotics|computer-use|lyria")


def list_models(key):
    """Valida a key e devolve [(id, nome)] dos modelos de chat que ela enxerga."""
    out, token = [], ""
    while True:
        q = "?pageSize=1000" + ("&pageToken=" + urllib.parse.quote(token) if token else "")
        with _open(key, "/models" + q) as r:
            data = json.load(r)
        for m in data.get("models", []):
            mid = m.get("name", "").removeprefix("models/")
            if "generateContent" in m.get("supportedGenerationMethods", []) and not _SKIP.search(mid):
                out.append((mid, m.get("displayName") or mid))
        token = data.get("nextPageToken")
        if not token:
            break
    if not out:
        raise GeminiError("A key é válida, mas não tem nenhum modelo de chat liberado.")

    def rank(item):
        i = item[0]
        v = re.search(r"(\d+(?:\.\d+)?)", i)
        return ("gemini" not in i, "flash" not in i, "preview" in i or "exp" in i,
                -(float(v.group(1)) if v else 0), i)
    return sorted(out, key=rank)


def test_model(key, model):
    body = {"contents": [{"role": "user", "parts": [{"text": "Responda só: ok"}]}]}
    with _open(key, f"/models/{model}:generateContent", body, timeout=60) as r:
        json.load(r)


def stream_chat(key, model, system, contents):
    """Gera os pedaços de texto da resposta conforme chegam."""
    body = {"contents": contents}
    if "gemma" in model:
        body["contents"] = [{"role": "user", "parts": [{"text": system}]},
                            {"role": "model", "parts": [{"text": "ok"}]}] + contents
    else:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    with _open(key, f"/models/{model}:streamGenerateContent?alt=sse", body, timeout=120) as r:
        try:
            for line in r:
                if not line.startswith(b"data:"):
                    continue
                d = json.loads(line[5:])
                if "error" in d:
                    raise GeminiError(d["error"].get("message", "Erro na resposta"))
                if d.get("promptFeedback", {}).get("blockReason"):
                    raise GeminiError("O Gemini bloqueou essa mensagem pelos filtros de segurança.")
                for c in d.get("candidates", [])[:1]:
                    for p in c.get("content", {}).get("parts", []):
                        if p.get("text") and not p.get("thought"):
                            yield p["text"]
        except (TimeoutError, OSError) as e:
            raise GeminiError(f"A conexão caiu no meio da resposta. ({e})")
