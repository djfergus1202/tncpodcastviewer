# Podcast TV Pitch Service (10-foot UI)

A premium, TV-channel-like web hub for pitching podcasts to TV channels and partners.  
It also generates a **static ZIP** of high-resolution HTML pages for offline sharing.

## Run locally
```bash
pip install -r requirements.txt
export PORT=8080
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

## Build a static HTML ZIP (for emailing to TV buyers)
```bash
curl -X POST http://localhost:8080/api/build
# Then download /api/build/{id}/download
```

## Customize content
Edit: `data/show.json`  
Replace images in: `app/static/assets/` (includes 4K hero background).

## Deploy
- Render: repo includes `render.yaml` and a `/healthz` endpoint
- Kubernetes: manifests in `k8s/`
