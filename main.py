import json, time, uuid, zipfile
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader, select_autoescape

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = Path(str((BASE_DIR / "data" / "show.json")))
OUT_DIR = Path(str((BASE_DIR / "out")))
OUT_DIR.mkdir(parents=True, exist_ok=True)

APP_NAME = "Podcast TV Pitch Service"

app = FastAPI(title=APP_NAME)
env = Environment(
    loader=FileSystemLoader(str(BASE_DIR / "app" / "templates")),
    autoescape=select_autoescape(["html"])
)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "app" / "static")), name="static")


def load_show() -> Dict[str, Any]:
    if not DATA_PATH.exists():
        raise RuntimeError(f"Missing show.json at {DATA_PATH}")
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def build_jsonld_episode(brand: Dict[str, Any], show: Dict[str, Any], ep: Dict[str, Any]) -> str:
    data = {
        "@context": "https://schema.org",
        "@type": "PodcastEpisode",
        "name": ep.get("title"),
        "description": ep.get("summary"),
        "datePublished": ep.get("publish_date"),
        "timeRequired": ep.get("runtime"),
        "partOfSeries": {"@type": "PodcastSeries", "name": show.get("title") or brand.get("name")},
        "url": ep.get("apple_url") or brand.get("apple_show_url") or brand.get("primary_cta_url"),
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def render_site(build_id: str) -> Path:
    payload = load_show()
    brand = payload["brand"]
    shows = payload.get("shows", [])
    assets = {
        "hero_4k": "/static/assets/hero_4k.jpg",
        "poster": "/static/assets/poster_2048x2732.jpg",
        "logo_square": "/static/assets/logo_square_1024.jpg",
    }

    bdir = OUT_DIR / build_id
    bdir.mkdir(parents=True, exist_ok=True)

    def write_html(rel: str, template: str, ctx: Dict[str, Any]):
        html = env.get_template(template).render(**ctx)
        path = bdir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")

    slides = []
    if shows and shows[0].get("episodes"):
        ep0 = shows[0]["episodes"][0]
        featured = {
            "hero": ep0["art"]["hero"], "poster": ep0["art"]["poster"],
            "title": ep0["title"], "lede": ep0["summary"],
            "meta": f'{ep0.get("publish_date","")} • {ep0.get("runtime","")}',
            "primary": f'/shows/{shows[0]["slug"]}/episodes/{ep0["slug"]}',
            "secondary": "/tv-pitch",
        }
        for sh in shows:
            for ep in sh.get("episodes", []):
                slides.append({
                    "hero": ep["art"]["hero"],
                    "title": ep["title"],
                    "lede": ep["summary"],
                    "meta": f'{ep.get("publish_date","")} • {ep.get("runtime","")}',
                    "primary": f'/shows/{sh["slug"]}/episodes/{ep["slug"]}',
                    "secondary": f'/shows/{sh["slug"]}',
                })
    else:
        featured = {
            "hero": assets["hero_4k"], "poster": assets["poster"],
            "title": brand.get("name",""), "lede": brand.get("tagline",""),
            "meta": "TV Pitch Hub", "primary": brand.get("primary_cta_url","#"),
            "secondary": "/tv-pitch",
        }

    write_html("index.html", "index.html", {"brand": brand, "shows": shows, "assets": assets, "featured_slide": featured, "slides": slides[:8]})
    write_html("tv-pitch/index.html", "tv_pitch.html", {"brand": brand, "shows": shows, "assets": assets})
    write_html("press-kit/index.html", "press_kit.html", {"brand": brand, "shows": shows, "assets": assets, "year": time.gmtime().tm_year})

    for sh in shows:
        write_html(f"shows/{sh['slug']}/index.html", "show.html", {"brand": brand, "show": sh, "assets": assets})
        for ep in sh.get("episodes", []):
            write_html(
                f"shows/{sh['slug']}/episodes/{ep['slug']}/index.html",
                "episode.html",
                {"brand": brand, "show": sh, "episode": ep, "assets": assets, "episode_jsonld": build_jsonld_episode(brand, sh, ep)}
            )

    # Copy static for standalone bundle
    import shutil
    shutil.copytree(BASE_DIR / "app" / "static", bdir / "static", dirs_exist_ok=True)
    (bdir / "data").mkdir(exist_ok=True)
    (bdir / "data" / "show.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return bdir


def zip_dir(src_dir: Path, zip_path: Path):
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for p in src_dir.rglob("*"):
            if p.is_file():
                z.write(p, arcname=str(p.relative_to(src_dir)))


@app.get("/healthz")
def healthz():
    return {"ok": True, "service": APP_NAME}


@app.get("/", response_class=HTMLResponse)
def live_home():
    payload = load_show()
    brand = payload["brand"]
    shows = payload.get("shows", [])
    assets = {"hero_4k": "/static/assets/hero_4k.jpg", "poster": "/static/assets/poster_2048x2732.jpg", "logo_square": "/static/assets/logo_square_1024.jpg"}

    slides = []
    if shows and shows[0].get("episodes"):
        ep0 = shows[0]["episodes"][0]
        featured = {"hero": ep0["art"]["hero"], "poster": ep0["art"]["poster"], "title": ep0["title"], "lede": ep0["summary"], "meta": f'{ep0.get("publish_date","")} • {ep0.get("runtime","")}', "primary": f'/shows/{shows[0]["slug"]}/episodes/{ep0["slug"]}', "secondary": "/tv-pitch"}
        for sh in shows:
            for ep in sh.get("episodes", []):
                slides.append({"hero": ep["art"]["hero"], "title": ep["title"], "lede": ep["summary"], "meta": f'{ep.get("publish_date","")} • {ep.get("runtime","")}', "primary": ep.get("apple_url") or brand.get("primary_cta_url","#"), "secondary": f'/shows/{sh["slug"]}'})
    else:
        featured = {"hero": assets["hero_4k"], "poster": assets["poster"], "title": brand.get("name",""), "lede": brand.get("tagline",""), "meta": "TV Pitch Hub", "primary": brand.get("primary_cta_url","#"), "secondary": "/tv-pitch"}

    html = env.get_template("index.html").render(brand=brand, shows=shows, assets=assets, featured_slide=featured, slides=slides[:8])
    return HTMLResponse(html)


@app.get("/tv-pitch", response_class=HTMLResponse)
def live_tv_pitch():
    payload = load_show()
    html = env.get_template("tv_pitch.html").render(brand=payload["brand"], shows=payload.get("shows", []), assets={"hero_4k": "/static/assets/hero_4k.jpg", "poster": "/static/assets/poster_2048x2732.jpg", "logo_square": "/static/assets/logo_square_1024.jpg"})
    return HTMLResponse(html)


@app.get("/press-kit", response_class=HTMLResponse)
def live_press_kit():
    payload = load_show()
    html = env.get_template("press_kit.html").render(brand=payload["brand"], shows=payload.get("shows", []), assets={"hero_4k": "/static/assets/hero_4k.jpg", "poster": "/static/assets/poster_2048x2732.jpg", "logo_square": "/static/assets/logo_square_1024.jpg"}, year=time.gmtime().tm_year)
    return HTMLResponse(html)


@app.get("/shows/{show_slug}", response_class=HTMLResponse)
def live_show(show_slug: str):
    payload = load_show()
    show = next((s for s in payload.get("shows", []) if s.get("slug") == show_slug), None)
    if not show:
        raise HTTPException(status_code=404, detail="Show not found")
    html = env.get_template("show.html").render(brand=payload["brand"], show=show, assets={"hero_4k": "/static/assets/hero_4k.jpg", "poster": "/static/assets/poster_2048x2732.jpg", "logo_square": "/static/assets/logo_square_1024.jpg"})
    return HTMLResponse(html)


@app.get("/shows/{show_slug}/episodes/{episode_slug}", response_class=HTMLResponse)
def live_episode(show_slug: str, episode_slug: str):
    payload = load_show()
    show = next((s for s in payload.get("shows", []) if s.get("slug") == show_slug), None)
    if not show:
        raise HTTPException(status_code=404, detail="Show not found")
    episode = next((e for e in show.get("episodes", []) if e.get("slug") == episode_slug), None)
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")
    html = env.get_template("episode.html").render(brand=payload["brand"], show=show, episode=episode, assets={"hero_4k": "/static/assets/hero_4k.jpg", "poster": "/static/assets/poster_2048x2732.jpg", "logo_square": "/static/assets/logo_square_1024.jpg"}, episode_jsonld=build_jsonld_episode(payload["brand"], show, episode))
    return HTMLResponse(html)


@app.post("/api/build")
def api_build():
    build_id = uuid.uuid4().hex[:10]
    bdir = render_site(build_id)
    zip_path = OUT_DIR / f"{build_id}.zip"
    zip_dir(bdir, zip_path)
    return {"build_id": build_id, "download": f"/api/build/{build_id}/download"}


@app.get("/api/build/{build_id}/download")
def api_download(build_id: str):
    zip_path = OUT_DIR / f"{build_id}.zip"
    if not zip_path.exists():
        raise HTTPException(status_code=404, detail="Build not found")
    return FileResponse(path=str(zip_path), filename=f"tv_pitch_site_{build_id}.zip", media_type="application/zip")
