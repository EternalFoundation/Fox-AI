"""Escolhe o provedor de IA: Gemini ou Mistral."""
import freellm
import gemini
import mistral

PROVIDERS = {
    "gemini": {"label": "Google Gemini", "module": gemini, "url": "https://aistudio.google.com/apikey"},
    "mistral": {"label": "Mistral AI", "module": mistral, "url": "https://console.mistral.ai/api-keys"},
    "freellm": {"label": "FreeLLMAPI", "module": freellm, "url": "https://github.com/tashfeenahmed/freellmapi"},
}


def configure(url):
    freellm.BASE = freellm.normalize(url)


def list_models(provider, key):
    return PROVIDERS[provider]["module"].list_models(key)


def test_model(provider, key, model):
    return PROVIDERS[provider]["module"].test_model(key, model)


def stream_chat(provider, key, model, system, contents):
    return PROVIDERS[provider]["module"].stream_chat(key, model, system, contents)
