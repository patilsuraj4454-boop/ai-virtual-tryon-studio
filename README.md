# AI Virtual Try-On, Studio Relighting & Promo Reel Engine

A studio tool for small fashion shops: composite a garment photo over a
model photo, relight the shot, pick a background scene, preview a catwalk
promo reel, export PNG frames, and generate ready-to-post ad copy with
hashtags — in English, Roman Marathi, or a mix.

## Quickstart

```bash
git clone <this-repo-url>
cd ai-virtual-tryon-studio
python app.py            # no pip install needed: stdlib only
```

Open http://localhost:8000. Set `HOST` / `PORT` to change the bind address.

With Docker instead:

```bash
docker build -t ai-virtual-tryon-studio .
docker run -p 8000:8000 ai-virtual-tryon-studio
# optional real-model mode:
docker run -p 8000:8000 -e REPLICATE_API_TOKEN=r8_... ai-virtual-tryon-studio
```

Run the tests (stdlib `unittest`, no pytest required):

```bash
python -m unittest discover -s tests -v
```

## What runs today (no API key)

Everything below works offline, with photos handled **client-side only in
the browser canvas — never uploaded to the server**:

- **Try-on compositing** — upload a model photo and a garment photo (or use
  the canvas-drawn sample figure/kurti), then position, scale and fade the
  garment with sliders.
- **Segmentation simulation** — a chroma/edge threshold slider makes the
  near-white background of a garment photo transparent with a soft edge.
  Labelled honestly in the UI: it is a threshold, **not** AI matting, and
  works best with garments shot on white.
- **Studio relighting** — Studio / Sunset / Neon / Soft Daylight presets
  plus brightness, contrast, warmth and vignette sliders.
- **Background scenes** — canvas gradients (Studio White, Sunset, Neon
  Night, Marigold Festive, Runway Dark).
- **Catwalk reel** — a 4-second canvas pan/zoom keyframe animation over
  the composited still; export the still or 6 reel frames as PNG downloads
  to stitch in any editor.
- **Ad copy + hashtags** (backend) — template + keyword-extraction engine
  (no LLM call): category-aware headlines, feature bullets, Indian-format
  price/promo line (discount %, you-save, delivery), Marathi/English/mix
  variants, and Instagram vs WhatsApp formatting with platform hashtag caps.

### API

| Endpoint | Description |
|---|---|
| `GET /` | Studio dashboard |
| `GET /health`, `GET /api/health` | Liveness check |
| `GET /api/status` | Provider configured booleans + model names (never the token) |
| `GET /api/demo` | Sample products, scenes, presets + a demo ad copy |
| `POST /api/adcopy` | `{product, price, mrp?, features, lang: en\|mr\|mix, platform: instagram\|whatsapp, shop?, location?, delivery_fee?}` |
| `POST /api/tryon` | Real IDM-VTON try-on (needs token, see below) |
| `POST /api/remove-bg` | Real background removal (needs token) |

## Real-model mode (optional, Replicate)

Set a token from [replicate.com](https://replicate.com) to enable a real
diffusion try-on model (**IDM-VTON**, `cuuupid/idm-vton` by default) and a
background-removal model (`cjwbw/rembg`):

```bash
REPLICATE_API_TOKEN=r8_... python app.py
# optional overrides:
# REPLICATE_TRYON_MODEL=owner/model   REPLICATE_BG_MODEL=owner/model
```

The integration is stdlib `urllib` only (`src/tryon_studio/providers.py`):
it creates a prediction with `Prefer: wait=60`, parses the result URL, and
returns a clean `503 {fallback: "canvas-simulation"}` when no token is set,
so the UI simply keeps using the canvas simulation.

**Privacy change in this mode:** clicking *Run AI try-on* or *AI remove
background* sends the uploaded photos from the browser through this server
to Replicate for inference. Nothing is sent until that explicit click, and
the dashboard states this. Without a token, no photo ever leaves the device.

Note: model input field names follow the default models' schemas
(`human_img` / `garm_img` / `category` for IDM-VTON, `image` for rembg).
If you point the env vars at a fork with a different schema, adjust
`providers.py` accordingly. Inference is billed per run by Replicate and
typically takes tens of seconds.

## Honest blockers / not included

- **True virtual try-on quality** needs the diffusion model above (API/GPU);
  the built-in compositing does not warp cloth to body pose, drape, or
  occlude arms/hair.
- **Pose estimation / body parsing** (keypoints, garment-region masks) is
  not implemented; fit is manual sliders.
- **Image-to-video**: the reel is pan/zoom over a still with PNG frame
  export, not a generated catwalk video — that needs a video model API.
- **Ad copy** is templates + keyword extraction, not an LLM; it is
  deterministic and editable, but will not invent fresh creative angles.
- No accounts, storage, or order/DM integration; exported PNGs and copied
  captions are posted manually.

## Layout

```
app.py                  stdlib HTTP server (dashboard + JSON API)
dashboard.html          single-file studio UI (inline CSS/JS, no CDN)
src/tryon_studio/
  copygen.py            ad-copy templates, validation, platform variants
  hashtags.py           keyword extraction, category + hashtag banks
  pricing.py            Indian-format ₹, discount/promo arithmetic
  providers.py          Replicate IDM-VTON + rembg integration, fallback
data/sample_products.json
tests/                  unittest suite (incl. mocked provider parsing)
Dockerfile              python:3.11-slim, non-root, healthcheck
```
