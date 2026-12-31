"""Optional real-model integration via Replicate (stdlib urllib only).

When REPLICATE_API_TOKEN is set, the server can call a diffusion virtual
try-on model (IDM-VTON by default) and a background-removal model on
Replicate. When it is absent, everything falls back to the in-browser
canvas simulation and no photo ever leaves the device.

Privacy: with a token configured AND the user explicitly clicking the
AI try-on / remove-background action, the two photos are sent from the
browser to this server and on to Replicate for inference. That is stated
in the UI and README. The token itself is never returned by any endpoint
(/api/status exposes configured booleans only).
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

API_BASE = "https://api.replicate.com/v1"
DEFAULT_TRYON_MODEL = "cuuupid/idm-vton"       # IDM-VTON diffusion try-on
DEFAULT_BG_MODEL = "cjwbw/rembg"               # background removal
_MODEL_RE = re.compile(r"^[\w.-]+/[\w.-]+$")


class ProviderError(RuntimeError):
    """Raised for provider/config problems with a user-safe message."""


def _token() -> str:
    return os.environ.get("REPLICATE_API_TOKEN", "").strip()


def tryon_model() -> str:
    return os.environ.get("REPLICATE_TRYON_MODEL", DEFAULT_TRYON_MODEL).strip()


def bg_model() -> str:
    return os.environ.get("REPLICATE_BG_MODEL", DEFAULT_BG_MODEL).strip()


def status() -> dict:
    """Configured booleans + model names only - never the token value."""
    configured = bool(_token())
    return {
        "replicate_configured": configured,
        "tryon_configured": configured,
        "background_removal_configured": configured,
        "tryon_model": tryon_model(),
        "background_removal_model": bg_model(),
        "mode": "replicate" if configured else "canvas-simulation-fallback",
        "note": ("AI actions send photos to Replicate for inference."
                 if configured else
                 "No token: photos stay in the browser (canvas simulation)."),
    }


def validate_image_ref(value, field: str) -> str:
    """Accept an https URL or a base64 data URI image; reject the rest."""
    text = str(value or "").strip()
    if text.startswith("https://") and len(text) < 2048:
        return text
    if re.match(r"^data:image/(png|jpe?g|webp);base64,[A-Za-z0-9+/=]+$",
                text) and len(text) < 12_000_000:
        return text
    raise ValueError(f"{field} must be an https image URL or a "
                     "data:image/...;base64 URI")


def parse_prediction(data: dict) -> dict:
    """Normalise a Replicate prediction payload (pure, unit-testable)."""
    if not isinstance(data, dict):
        raise ProviderError("unexpected provider response")
    output = data.get("output")
    urls: list[str] = []
    if isinstance(output, str) and output:
        urls = [output]
    elif isinstance(output, list):
        urls = [u for u in output if isinstance(u, str) and u]
    elif isinstance(output, dict):
        urls = [v for v in output.values() if isinstance(v, str)
                and v.startswith("http")]
    return {
        "id": data.get("id"),
        "status": data.get("status") or "unknown",
        "output_urls": urls,
        "result_url": urls[0] if urls else None,
        "error": data.get("error"),
        "model": data.get("model"),
    }


def _urllib_transport(url: str, headers: dict, payload: dict) -> dict:
    request = urllib.request.Request(
        url, method="POST", data=json.dumps(payload).encode(),
        headers={**headers, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise ProviderError(f"provider HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise ProviderError(f"provider request failed: {exc}") from exc


def create_prediction(model: str, model_input: dict,
                      transport=None) -> dict:
    """Create a prediction; transport is injectable for mocked tests."""
    token = _token()
    if not token:
        raise ProviderError(
            "REPLICATE_API_TOKEN not configured - canvas simulation fallback")
    if not _MODEL_RE.match(model or ""):
        raise ProviderError(f"invalid model slug: {model!r} (want owner/name)")
    url = f"{API_BASE}/models/{model}/predictions"
    headers = {"Authorization": f"Bearer {token}", "Prefer": "wait=60"}
    send = transport or _urllib_transport
    return parse_prediction(send(url, headers, {"input": model_input}))


def run_tryon(human_image, garment_image, category: str = "upper_body",
              transport=None) -> dict:
    """IDM-VTON-style try-on. Input field names follow the model's schema;
    adjust via a forked model slug if your deployment differs."""
    if category not in ("upper_body", "lower_body", "dresses"):
        raise ValueError("category must be upper_body, lower_body or dresses")
    model_input = {
        "human_img": validate_image_ref(human_image, "human_image"),
        "garm_img": validate_image_ref(garment_image, "garment_image"),
        "category": category,
        "garment_des": "garment",
    }
    result = create_prediction(tryon_model(), model_input, transport)
    result["provider"] = "replicate"
    result["kind"] = "virtual-tryon"
    return result


def run_remove_background(image, transport=None) -> dict:
    model_input = {"image": validate_image_ref(image, "image")}
    result = create_prediction(bg_model(), model_input, transport)
    result["provider"] = "replicate"
    result["kind"] = "background-removal"
    return result
