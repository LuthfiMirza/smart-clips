"""Smart-Clips AI — FastAPI Server & REST API."""
import json
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Optional

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from backend.config import CLIPS_DIR, DOWNLOADS_DIR, FACECAM_PRESETS, FRONTEND_DIR, PREVIEWS_DIR, PRODUCTS_DIR, STORIES_DIR
from backend.database import (
    create_affiliate_product,
    create_brand_profile,
    create_explainer_story,
    create_live_monitor,
    create_project,
    delete_affiliate_product,
    delete_brand_profile,
    delete_clip,
    delete_explainer_story,
    delete_project,
    get_affiliate_product,
    get_all_settings,
    get_brand_profile,
    get_clip,
    get_explainer_story,
    get_live_monitor,
    get_project,
    init_db,
    list_affiliate_products,
    list_brand_profiles,
    list_clips,
    list_explainer_stories,
    list_live_monitors,
    list_post_logs,
    list_projects,
    update_affiliate_product,
    update_brand_profile,
    update_clip,
    update_explainer_story,
    update_settings,
)
from backend.models import (
    BrandProfileUpdate,
    CreateAffiliateProductRequest,
    CreateBrandProfileRequest,
    CreateProjectRequest,
    GenerateStoryboardRequest,
    InspectURLRequest,
    PublishClipRequest,
    SettingsUpdateRequest,
    StartLiveMonitorRequest,
    UpdateClipRequest,
    UpdateStoryScenesRequest,
)
from backend.services.campaign_presets import list_campaign_presets_status, resolve_channel_group
from backend.services.explainer_renderer import render_explainer_story_video
from backend.services.explainer_script_engine import generate_explainer_storyboard
from backend.services.live_watcher import start_monitor_thread, stop_monitor_thread
from backend.services.pipeline import reanalyze_project_highlights, rerender_existing_clip, run_vod_pipeline
from backend.services.social_poster import publish_clip_multi
from backend.services.video_editor import SUBTITLE_STYLES
from backend.services.youtube_ingestor import inspect_youtube_url

init_db()

app = FastAPI(
    title="Smart-Clips AI Studio",
    description="Auto-Clip YouTube VOD & Live Stream -> 9:16 Podcast/Gaming Split-Screen + Karaoke Subtitles -> TikTok & Instagram Reels",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def disable_static_cache(request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response

# Mount media & static frontend assets
app.mount("/media/clips", StaticFiles(directory=str(CLIPS_DIR)), name="media_clips")
app.mount("/media/previews", StaticFiles(directory=str(PREVIEWS_DIR)), name="media_previews")
app.mount("/media/products", StaticFiles(directory=str(PRODUCTS_DIR)), name="media_products")
app.mount("/media/stories", StaticFiles(directory=str(STORIES_DIR)), name="media_stories")
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static_frontend")


def _serialize_clip(c: dict) -> dict:
    item = dict(c)
    clip_id = item["id"]
    vp = Path(item.get("video_path") or "")
    tp = Path(item.get("thumbnail_path") or "")
    item["video_url"] = f"/media/clips/{clip_id}/{vp.name}" if vp.exists() else ""
    item["thumbnail_url"] = f"/media/clips/{clip_id}/{tp.name}" if tp.exists() else ""
    try:
        item["facecam_box"] = json.loads(item["facecam_box_json"]) if item.get("facecam_box_json") else None
    except Exception:
        item["facecam_box"] = None
    return item


def _serialize_project(p: dict) -> dict:
    item = dict(p)
    pp = Path(item.get("preview_frame_path") or "")
    item["preview_frame_url"] = f"/media/previews/{pp.name}" if pp.exists() else ""
    item["channel_group"] = resolve_channel_group(
        item.get("campaign_preset"),
        item.get("channel"),
        item.get("title"),
    )
    try:
        item["facecam_box"] = json.loads(item["facecam_box_json"]) if item.get("facecam_box_json") else None
    except Exception:
        item["facecam_box"] = None
    try:
        item["audio_analysis"] = json.loads(item["audio_spikes_json"]) if item.get("audio_spikes_json") else None
    except Exception:
        item["audio_analysis"] = None
    try:
        item["chat_spikes"] = json.loads(item["chat_spikes_json"]) if item.get("chat_spikes_json") else []
    except Exception:
        item["chat_spikes"] = []
    # Omit huge raw transcript from list payloads unless needed
    item.pop("transcript_json", None)
    item.pop("audio_spikes_json", None)
    item.pop("chat_spikes_json", None)
    return item


@app.get("/", response_class=HTMLResponse)
def serve_dashboard():
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        return HTMLResponse("<h1>Smart-Clips AI Backend Running</h1><p>Frontend index.html belum ditemukan.</p>")
    return FileResponse(str(index_file))


@app.get("/api/health")
def health_check():
    settings = get_all_settings()
    return {
        "status": "ok",
        "gemini_configured": bool(settings.get("gemini_api_key", "").strip()),
        "tiktok_configured": bool(settings.get("tiktok_access_token", "").strip()),
        "instagram_configured": bool(settings.get("instagram_access_token", "").strip() and settings.get("instagram_user_id", "").strip()),
        "facecam_presets": FACECAM_PRESETS,
        "subtitle_styles": list(SUBTITLE_STYLES.keys()) + ["none"],
        "campaigns": list_campaign_presets_status(),
    }


@app.get("/api/campaigns")
def api_list_campaigns():
    return {"campaigns": list_campaign_presets_status()}


# ---- URL Inspection ----

@app.post("/api/inspect")
def api_inspect_url(req: InspectURLRequest):
    try:
        info = inspect_youtube_url(req.youtube_url.strip())
        return {"ok": True, "info": info}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---- Projects (VOD & Instant Live Capture) ----

@app.get("/api/projects")
def api_list_projects():
    projects = [_serialize_project(p) for p in list_projects()]
    return {"projects": projects}


@app.get("/api/projects/{project_id}")
def api_get_project(project_id: str):
    proj = get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Proyek tidak ditemukan")
    clips = [_serialize_clip(c) for c in list_clips(project_id=project_id)]
    return {"project": _serialize_project(proj), "clips": clips}


@app.post("/api/projects")
def api_create_project(req: CreateProjectRequest, background_tasks: BackgroundTasks):
    project_id = f"proj_{uuid.uuid4().hex[:10]}"
    facecam_json = json.dumps(req.facecam_box.model_dump()) if req.facecam_box else ""

    proj = create_project({
        "id": project_id,
        "youtube_url": req.youtube_url.strip(),
        "title": "Memuat informasi video...",
        "content_type": req.content_type,
        "campaign_preset": req.campaign_preset,
        "layout_mode": req.layout_mode,
        "subtitle_style": req.subtitle_style,
        "facecam_preset": req.facecam_preset,
        "facecam_box_json": facecam_json,
        "status": "queued",
        "progress": 2,
        "status_message": "Memulai Smart-Clips AI pipeline...",
    })

    background_tasks.add_task(
        run_vod_pipeline,
        project_id=project_id,
        clip_count=req.clip_count,
        min_duration=req.min_duration,
        max_duration=req.max_duration,
        hook_banner=req.hook_banner,
        max_video_minutes=req.max_video_minutes,
    )
    return {"ok": True, "project": _serialize_project(proj)}


@app.post("/api/projects/{project_id}/reanalyze")
def api_reanalyze_project(
    project_id: str,
    background_tasks: BackgroundTasks,
    campaign_preset: Optional[str] = None,
):
    proj = get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Proyek tidak ditemukan")
    from backend.database import update_project
    upd = {
        "status": "processing",
        "progress": 10,
        "status_message": "🎯 Memulai analisis ulang Hook & Momen Viral V2 (tanpa download ulang audio)...",
        "error_message": "",
    }
    if campaign_preset:
        upd["campaign_preset"] = campaign_preset
    update_project(project_id, **upd)
    background_tasks.add_task(
        reanalyze_project_highlights,
        project_id=project_id,
        clip_count=4,
        min_duration=25,
        max_duration=45,
        hook_banner=True,
    )
    return {"ok": True, "project": _serialize_project(get_project(project_id))}


@app.post("/api/projects/{project_id}/retry")
def api_retry_project(project_id: str, background_tasks: BackgroundTasks):
    proj = get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Proyek tidak ditemukan")
    from backend.database import update_project
    update_project(
        project_id,
        status="queued",
        progress=2,
        status_message="Memulai ulang dengan Turbo Smart-Clips pipeline...",
        error_message="",
    )
    background_tasks.add_task(
        run_vod_pipeline,
        project_id=project_id,
        clip_count=5,
        min_duration=20,
        max_duration=60,
        hook_banner=True,
    )
    return {"ok": True, "project": _serialize_project(get_project(project_id))}


@app.delete("/api/projects/{project_id}")
def api_delete_project(project_id: str):
    proj = get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Proyek tidak ditemukan")
    # Terminate any active yt-dlp/ffmpeg subprocess targeting this project directory
    subprocess.run(["pkill", "-f", project_id], capture_output=True)
    # Cleanup clips on disk
    for c in list_clips(project_id=project_id):
        cdir = CLIPS_DIR / c["id"]
        if cdir.exists():
            shutil.rmtree(cdir, ignore_errors=True)
    # Cleanup download dir
    ddir = DOWNLOADS_DIR / project_id
    if ddir.exists():
        shutil.rmtree(ddir, ignore_errors=True)
    delete_project(project_id)
    return {"ok": True}


# ---- Clips ----

@app.get("/api/clips")
def api_list_clips(project_id: Optional[str] = None):
    proj_map = {p["id"]: _serialize_project(p) for p in list_projects(limit=200)}
    clips = []
    for c in list_clips(project_id=project_id):
        sc = _serialize_clip(c)
        parent = proj_map.get(c["project_id"], {})
        sc["channel_group"] = parent.get("channel_group", "general")
        sc["channel_name"] = parent.get("channel") or "YouTube"
        sc["campaign_preset"] = parent.get("campaign_preset") or "none"
        clips.append(sc)
    return {"clips": clips}


@app.patch("/api/clips/{clip_id}")
def api_update_clip(clip_id: str, req: UpdateClipRequest, background_tasks: BackgroundTasks):
    clip = get_clip(clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Klip tidak ditemukan")

    updates = {}
    if req.title is not None:
        updates["title"] = req.title
    if req.hook_text is not None:
        updates["hook_text"] = req.hook_text
    if req.caption is not None:
        updates["caption"] = req.caption
    if req.hashtags is not None:
        updates["hashtags"] = req.hashtags
    if req.start_time is not None:
        updates["start_time"] = req.start_time
    if req.end_time is not None:
        updates["end_time"] = req.end_time
    if req.layout_mode is not None:
        updates["layout_mode"] = req.layout_mode
    if req.subtitle_style is not None:
        updates["subtitle_style"] = req.subtitle_style
    if req.facecam_box is not None:
        updates["facecam_box_json"] = json.dumps(req.facecam_box.model_dump())

    updated = update_clip(clip_id, **updates)
    if req.rerender:
        update_clip(clip_id, status="rendering")
        background_tasks.add_task(rerender_existing_clip, clip_id)
        updated = get_clip(clip_id)

    return {"ok": True, "clip": _serialize_clip(updated)}


@app.get("/api/clips/{clip_id}/download")
def api_download_clip(clip_id: str):
    clip = get_clip(clip_id)
    if not clip or not clip.get("video_path"):
        raise HTTPException(status_code=404, detail="Video klip belum tersedia")
    vp = Path(clip["video_path"])
    if not vp.exists():
        raise HTTPException(status_code=404, detail="File MP4 tidak ditemukan di server")
    safe_name = "".join(ch if ch.isalnum() or ch in (" ", "-", "_") else "" for ch in (clip.get("title") or clip_id))[:45].strip() or clip_id
    return FileResponse(str(vp), media_type="video/mp4", filename=f"{safe_name}_9x16.mp4")


@app.delete("/api/clips/{clip_id}")
def api_delete_clip(clip_id: str):
    cdir = CLIPS_DIR / clip_id
    if cdir.exists():
        shutil.rmtree(cdir, ignore_errors=True)
    delete_clip(clip_id)
    return {"ok": True}


# ---- Social Auto-Posting (TikTok & Instagram Reels) ----

@app.post("/api/clips/{clip_id}/publish")
def api_publish_clip(clip_id: str, req: PublishClipRequest):
    result = publish_clip_multi(
        clip_id=clip_id,
        platforms=req.platforms,
        caption_override=req.caption_override,
        privacy_level=req.privacy_level,
    )
    return result


@app.get("/api/post-logs")
def api_post_logs(clip_id: Optional[str] = None):
    return {"logs": list_post_logs(clip_id=clip_id)}


# ---- Real-Time YouTube Live Stream Monitors ----

@app.get("/api/live-monitors")
def api_list_live_monitors():
    return {"monitors": list_live_monitors()}


@app.post("/api/live-monitors")
def api_start_live_monitor(req: StartLiveMonitorRequest):
    monitor_id = f"mon_{uuid.uuid4().hex[:10]}"
    facecam_json = json.dumps(req.facecam_box.model_dump()) if req.facecam_box else ""
    mon = create_live_monitor({
        "id": monitor_id,
        "youtube_url": req.youtube_url.strip(),
        "title": "Menghubungkan ke Live Stream...",
        "content_type": req.content_type,
        "layout_mode": req.layout_mode,
        "subtitle_style": req.subtitle_style,
        "facecam_preset": req.facecam_preset,
        "facecam_box_json": facecam_json,
        "chunk_seconds": req.chunk_seconds,
        "auto_clip_threshold": req.auto_clip_threshold,
        "auto_post": 1 if req.auto_post else 0,
        "status": "running",
    })
    start_monitor_thread(monitor_id)
    return {"ok": True, "monitor": mon}


@app.post("/api/live-monitors/{monitor_id}/stop")
def api_stop_live_monitor(monitor_id: str):
    mon = get_live_monitor(monitor_id)
    if not mon:
        raise HTTPException(status_code=404, detail="Live monitor tidak ditemukan")
    stop_monitor_thread(monitor_id)
    return {"ok": True, "monitor": get_live_monitor(monitor_id)}


# ---- Settings ----

@app.get("/api/settings")
def api_get_settings():
    return {"settings": get_all_settings()}


@app.post("/api/settings")
def api_update_settings(req: SettingsUpdateRequest):
    updated = update_settings(req.settings)
    return {"ok": True, "settings": updated}


# ==============================================================================
# AI EXPLAINER & AFFILIATE STUDIO API (Completely Separated from Clipper Studio)
# ==============================================================================

def _serialize_product(prod: dict) -> dict:
    item = dict(prod)
    ip = Path(item.get("image_path") or "")
    item["image_url"] = f"/media/products/{ip.name}" if ip.exists() and ip.is_file() else ""
    try:
        item["key_points"] = json.loads(item.get("key_points_json") or "[]")
    except Exception:
        item["key_points"] = []
    return item


def _serialize_explainer(st: dict, brand_map: Optional[dict] = None, prod_map: Optional[dict] = None) -> dict:
    item = dict(st)
    sid = item["id"]
    vp = Path(item.get("video_path") or "")
    tp = Path(item.get("thumbnail_path") or "")
    item["video_url"] = f"/media/stories/{sid}/{vp.name}" if vp.exists() and vp.is_file() else ""
    item["thumbnail_url"] = f"/media/stories/{sid}/{tp.name}" if tp.exists() and tp.is_file() else ""
    try:
        item["scenes"] = json.loads(item.get("scenes_json") or "[]")
    except Exception:
        item["scenes"] = []
    if brand_map is not None:
        b = brand_map.get(item.get("brand_id"), {})
        item["brand_name"] = b.get("name", item.get("brand_id", ""))
        item["brand_handle"] = b.get("handle", "")
    if prod_map is not None and item.get("product_id"):
        pr = prod_map.get(item["product_id"], {})
        item["product_name"] = pr.get("name", "")
        item["product_price"] = pr.get("price_text", "")
        item["affiliate_url"] = pr.get("affiliate_url", "")
    return item


@app.get("/api/brands")
def api_list_brands():
    return {"brands": list_brand_profiles()}


@app.post("/api/brands")
def api_create_brand(req: CreateBrandProfileRequest):
    bid = f"acc_{uuid.uuid4().hex[:8]}"
    created = create_brand_profile({
        "id": bid,
        "name": req.name.strip(),
        "handle": req.handle.strip(),
        "niche": req.niche,
        "description": req.description,
        "bg_color": req.bg_color,
        "accent_color": req.accent_color,
        "voice_name": req.voice_name,
        "voice_rate": req.voice_rate,
        "affiliate_enabled": int(req.affiliate_enabled),
        "default_hashtags": req.default_hashtags,
    })
    return {"ok": True, "brand": created}


@app.patch("/api/brands/{brand_id}")
def api_update_brand(brand_id: str, req: BrandProfileUpdate):
    if not get_brand_profile(brand_id):
        raise HTTPException(status_code=404, detail="Brand profile tidak ditemukan")
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    updated = update_brand_profile(brand_id, **updates)
    return {"ok": True, "brand": updated}


@app.delete("/api/brands/{brand_id}")
def api_delete_brand(brand_id: str):
    if not get_brand_profile(brand_id):
        raise HTTPException(status_code=404, detail="Brand profile tidak ditemukan")
    delete_brand_profile(brand_id)
    return {"ok": True}


@app.get("/api/products")
def api_list_products(brand_id: Optional[str] = None):
    prods = [_serialize_product(p) for p in list_affiliate_products(brand_id=brand_id)]
    return {"products": prods}


@app.post("/api/products")
def api_create_product(req: CreateAffiliateProductRequest):
    pid = f"prod_{uuid.uuid4().hex[:8]}"
    created = create_affiliate_product({
        "id": pid,
        "brand_id": req.brand_id,
        "name": req.name.strip(),
        "price_text": req.price_text.strip(),
        "key_points_json": json.dumps([k.strip() for k in req.key_points if k.strip()], ensure_ascii=False),
        "affiliate_url": req.affiliate_url.strip(),
        "image_path": "",
        "badge_text": req.badge_text.strip() or "CERTIFIED",
    })
    return {"ok": True, "product": _serialize_product(created)}


@app.post("/api/products/{product_id}/image")
async def api_upload_product_image(product_id: str, file: UploadFile = File(...)):
    prod = get_affiliate_product(product_id)
    if not prod:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")
    ext = Path(file.filename or "img.png").suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp"}:
        ext = ".png"
    dest = PRODUCTS_DIR / f"{product_id}{ext}"
    data = await file.read()
    dest.write_bytes(data)
    updated = update_affiliate_product(product_id, image_path=str(dest))
    return {"ok": True, "product": _serialize_product(updated)}


@app.delete("/api/products/{product_id}")
def api_delete_product(product_id: str):
    prod = get_affiliate_product(product_id)
    if not prod:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")
    ip = Path(prod.get("image_path") or "")
    if ip.exists() and ip.is_file():
        ip.unlink(missing_ok=True)
    delete_affiliate_product(product_id)
    return {"ok": True}


@app.get("/api/explainers")
def api_list_explainers(brand_id: Optional[str] = None):
    b_map = {b["id"]: b for b in list_brand_profiles()}
    p_map = {p["id"]: p for p in list_affiliate_products()}
    items = [_serialize_explainer(s, b_map, p_map) for s in list_explainer_stories(brand_id=brand_id)]
    return {"explainers": items}


@app.post("/api/explainers/generate")
def api_generate_explainer(req: GenerateStoryboardRequest, background_tasks: BackgroundTasks):
    brand = get_brand_profile(req.brand_id)
    if not brand:
        raise HTTPException(status_code=404, detail="Brand profile tidak ditemukan")
    product = get_affiliate_product(req.product_id) if req.product_id else None
    settings = get_all_settings()

    plan = generate_explainer_storyboard(
        topic=req.topic.strip(),
        brand=brand,
        product=product,
        reference_notes=req.reference_notes,
        scene_count=req.scene_count,
        gemini_api_key=settings.get("gemini_api_key", ""),
        gemini_model=settings.get("gemini_model", "gemini-4-hydrogen"),
    )

    story_id = f"exp_{uuid.uuid4().hex[:10]}"
    hashtags_str = " ".join(t if t.startswith("#") else f"#{t.lstrip('#')}" for t in plan.hashtags)
    created = create_explainer_story({
        "id": story_id,
        "brand_id": brand["id"],
        "product_id": product["id"] if product else "",
        "topic": req.topic.strip(),
        "title": plan.title,
        "hook_line": plan.hook_summary,
        "caption": plan.caption,
        "hashtags": hashtags_str,
        "scenes_json": json.dumps([s.model_dump() for s in plan.scenes], ensure_ascii=False),
        "visual_style": req.visual_style,
        "status": "rendering",
        "progress": 5,
        "status_message": "Storyboard @hasyaapp selesai! Memulai render video 9:16 + Voiceover...",
    })

    background_tasks.add_task(render_explainer_story_video, story_id)
    b_map = {brand["id"]: brand}
    p_map = {product["id"]: product} if product else {}
    return {"ok": True, "explainer": _serialize_explainer(created, b_map, p_map)}


@app.patch("/api/explainers/{story_id}")
def api_update_explainer(story_id: str, req: UpdateStoryScenesRequest):
    if not get_explainer_story(story_id):
        raise HTTPException(status_code=404, detail="Explainer story tidak ditemukan")
    upd = {}
    if req.title is not None:
        upd["title"] = req.title
    if req.caption is not None:
        upd["caption"] = req.caption
    if req.hashtags is not None:
        upd["hashtags"] = req.hashtags
    if req.visual_style is not None:
        upd["visual_style"] = req.visual_style
    if req.scenes is not None:
        upd["scenes_json"] = json.dumps([s.model_dump() for s in req.scenes], ensure_ascii=False)
    updated = update_explainer_story(story_id, **upd)
    return {"ok": True, "explainer": _serialize_explainer(updated)}


@app.post("/api/explainers/{story_id}/render")
def api_render_explainer(story_id: str, background_tasks: BackgroundTasks):
    if not get_explainer_story(story_id):
        raise HTTPException(status_code=404, detail="Explainer story tidak ditemukan")
    update_explainer_story(story_id, status="rendering", progress=5, status_message="Menyiapkan ulang render video 9:16...")
    background_tasks.add_task(render_explainer_story_video, story_id)
    return {"ok": True}


@app.get("/api/explainers/{story_id}/download")
def api_download_explainer(story_id: str):
    st = get_explainer_story(story_id)
    if not st or not st.get("video_path") or not Path(st["video_path"]).exists():
        raise HTTPException(status_code=404, detail="File video explainer belum tersedia")
    safe_name = "".join(ch if ch.isalnum() or ch in (" ", "_", "-") else "" for ch in (st.get("title") or story_id))[:50].strip().replace(" ", "_")
    return FileResponse(path=st["video_path"], media_type="video/mp4", filename=f"AI_Explainer_{safe_name or story_id}.mp4")


@app.delete("/api/explainers/{story_id}")
def api_delete_explainer(story_id: str):
    if not get_explainer_story(story_id):
        raise HTTPException(status_code=404, detail="Explainer story tidak ditemukan")
    sdir = STORIES_DIR / story_id
    if sdir.exists():
        shutil.rmtree(sdir, ignore_errors=True)
    delete_explainer_story(story_id)
    return {"ok": True}

