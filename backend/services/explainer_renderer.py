"""AI Explainer & Soft-Affiliate 3D WebGL Renderer (@hasyaapp Style — 100% Local Free).
Pipeline:
  1. Synthesizes natural Indonesian Neural Voiceover per scene via edge-tts
     AND captures exact millisecond WordBoundary timestamps for every word.
  2. Mixes voiceover with a subtle copyright-free dark-studio ambient pad (-25 dB).
  3. Drives Chrome Headless (Hardware Metal WebGL2 + Three.js + Retina 1080x1920)
     frame-by-frame via Chrome DevTools Protocol:
       - Real 3D rotating/exploding objects, flowing 311V energy particles,
         400-unit 3D charger matrix, live charging curve, & 3D revolving product pedestal
       - Exact word-by-word kinetic typography + Figma Blue Selection Box synced to speech!
  4. Pipes 1080x1920 frames straight into FFmpeg -> H.264 / AAC MP4 ready for TikTok & Reels!
"""
import asyncio
import base64
import json
import shutil
import socket
import subprocess
import tempfile
import time
import traceback
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import edge_tts
import websockets
from google import genai

from backend.config import FRONTEND_DIR, STORIES_DIR
from backend.database import (
    get_affiliate_product,
    get_brand_profile,
    get_explainer_story,
    get_setting,
    update_explainer_story,
)

DEMO_3D_ASSETS_DIR = STORIES_DIR / "demo_3d_assets"

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
]
RENDER_FPS = 24
SCENE_PAUSE_SEC = 0.38


def _find_chrome_binary() -> Optional[str]:
    for c in CHROME_CANDIDATES:
        if Path(c).exists():
            return c
    return shutil.which("google-chrome") or shutil.which("chromium")


def _get_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _probe_duration(path: Path, fallback: float = 4.0) -> float:
    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(path),
            ],
            timeout=15,
        ).decode().strip()
        return max(1.8, float(out))
    except Exception:
        return fallback


async def _synthesize_tts_with_words_async(
    text: str,
    voice: str,
    rate: str,
    out_mp3: Path,
) -> List[Dict[str, Any]]:
    comm = edge_tts.Communicate(
        text=text,
        voice=voice or "id-ID-ArdiNeural",
        rate=rate or "+6%",
        boundary="WordBoundary",
    )
    words: List[Dict[str, Any]] = []
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    with out_mp3.open("wb") as f:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                f.write(chunk["data"])
            elif ctype == "WordBoundary":
                st = round(float(chunk["offset"]) / 1e7, 3)
                du = round(float(chunk["duration"]) / 1e7, 3)
                words.append({
                    "text": str(chunk["text"]),
                    "start": st,
                    "end": round(st + max(0.08, du), 3),
                })
    return words


def synthesize_scene_voiceover_and_words(
    text: str,
    voice: str,
    rate: str,
    out_mp3: Path,
) -> Tuple[float, List[Dict[str, Any]]]:
    """Generate scene MP3 + exact millisecond word timestamps for Figma Blue-Box word-by-word sync."""
    words: List[Dict[str, Any]] = []
    try:
        words = asyncio.run(_synthesize_tts_with_words_async(text, voice, rate, out_mp3))
    except Exception as exc:
        print(f"[Explainer 3D TTS] edge-tts error ({exc}), falling back to silent audio")
        est = max(3.5, len(text.split()) * 0.38)
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                "-t", f"{est:.2f}", "-c:a", "libmp3lame", str(out_mp3),
            ],
            check=True,
            capture_output=True,
        )

    dur = _probe_duration(out_mp3, fallback=max(3.5, len(text.split()) * 0.38))

    # Fallback word timing if WordBoundary wasn't emitted
    if not words:
        tokens = text.split()
        step = max(0.18, (dur - 0.2) / max(1, len(tokens)))
        for idx, tok in enumerate(tokens):
            st = round(0.08 + idx * step, 3)
            words.append({"text": tok, "start": st, "end": round(st + step * 0.9, 3)})

    return dur, words


def _build_mixed_audio_track(
    scene_mp3s: List[Tuple[Path, float]],
    out_m4a: Path,
) -> float:
    """Concatenate all scene voiceovers (with clean breath gaps) + mix subtle dark-studio ambient pad."""
    padded_wavs: List[Path] = []
    total_dur = 0.0
    work_dir = out_m4a.parent

    for idx, (mp3, scene_dur) in enumerate(scene_mp3s, start=1):
        pw = work_dir / f"aud_{idx:02d}.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(mp3),
                "-af", f"apad=whole_dur={scene_dur:.3f},atrim=0:{scene_dur:.3f},aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo",
                str(pw),
            ],
            check=True,
            capture_output=True,
            timeout=60,
        )
        padded_wavs.append(pw)
        total_dur += scene_dur

    concat_txt = work_dir / "audio_concat.txt"
    concat_txt.write_text(
        "\n".join(f"file '{p.resolve()}'" for p in padded_wavs) + "\n",
        encoding="utf-8",
    )
    voice_raw = work_dir / "voice_all.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(voice_raw)],
        check=True,
        capture_output=True,
        timeout=90,
    )

    # Mix subtle copyright-free dark-studio ambient chord pad underneath voiceover (-26 dB)
    fade_out_st = max(0.5, total_dur - 1.4)
    fc = (
        f"sine=f=110:d={total_dur:.2f},volume=0.022[b1];"
        f"sine=f=164.81:d={total_dur:.2f},volume=0.015[b2];"
        f"[b1][b2]amix=inputs=2,lowpass=f=380,afade=t=in:st=0:d=1.0,afade=t=out:st={fade_out_st:.2f}:d=1.4[pad];"
        f"[0:a]volume=1.15[vo];"
        f"[vo][pad]amix=inputs=2:duration=first:dropout_transition=2,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[aout]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(voice_raw),
            "-filter_complex", fc,
            "-map", "[aout]",
            "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
            str(out_m4a),
        ],
        check=True,
        capture_output=True,
        timeout=120,
    )
    return total_dur


def _encode_file_data_uri(path: Path) -> str:
    if not path.exists() or not path.is_file():
        return ""
    ext = path.suffix.lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else ("image/webp" if ext == "webp" else "image/png")
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _encode_product_data_uri(product: Optional[Dict[str, Any]]) -> str:
    if not product or not product.get("image_path"):
        return ""
    return _encode_file_data_uri(Path(product["image_path"]))


def generate_scene_ai_image(
    prompt: str,
    out_path: Path,
    gemini_api_key: str,
    model: str = "gemini-nano-banana-2.1",
) -> Optional[Path]:
    """Generate a 9:16 photorealistic 3D dark-studio render using Gemini Nano Banana 2.1 (Interactions API)."""
    if not gemini_api_key or not gemini_api_key.strip() or not prompt.strip():
        return None
    if out_path.exists() and out_path.stat().st_size > 10_000:
        return out_path
    try:
        client = genai.Client(api_key=gemini_api_key.strip())
        interaction = client.interactions.create(
            model=model,
            input=prompt.strip(),
            response_format={
                "type": "image",
                "mime_type": "image/jpeg",
                "aspect_ratio": "9:16",
                "image_size": "1K",
            },
        )
        generated_image = getattr(interaction, "output_image", None)
        if generated_image and getattr(generated_image, "data", None):
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(base64.b64decode(generated_image.data))
            return out_path
    except Exception as exc:
        print(f"[Explainer AI 3D Image] Fallback to local 3D WebGL ({exc})")
    return None


def _resolve_scene_visual_asset(
    story_topic: str,
    sc: Dict[str, Any],
    scene_idx: int,
    work_dir: Path,
    gemini_api_key: str,
    has_product_photo: bool,
) -> str:
    """
    Hybrid Realism Visual Resolver:
      1. Skip `grid_400` (always uses interactive 400-unit Three.js 3D matrix)
         and skip `product_card` if user already uploaded a real product photo.
      2. Reuse cached AI 3D image in `work_dir` if already generated.
      3. Generate fresh photorealistic 3D studio render via Gemini Nano Banana 2.1 if API key is set.
      4. Use bundled photorealistic demo 3D studio assets for charger/adaptor/kabel topics.
      5. Otherwise return "" -> triggers upgraded Rounded Three.js + Procedural PCB HD WebGL fallback!
    """
    motif = (sc.get("visual_motif") or "").lower().strip()
    if motif == "grid_400":
        return ""
    if motif == "product_card" and has_product_photo:
        return ""

    # 1. Cached scene render
    for ext in ("jpg", "png", "webp"):
        cached = work_dir / f"scene_{scene_idx:02d}_ai.{ext}"
        if cached.exists() and cached.stat().st_size > 10_000:
            return _encode_file_data_uri(cached)

    # 2. Live Gemini Nano Banana 2.1 generation when API key is configured
    vprompt = (sc.get("visual_prompt") or "").strip()
    if gemini_api_key and vprompt:
        gen_path = generate_scene_ai_image(vprompt, work_dir / f"scene_{scene_idx:02d}_ai.jpg", gemini_api_key)
        if gen_path:
            return _encode_file_data_uri(gen_path)

    # 3. Bundled photorealistic 3D studio assets for charger / kabel / adaptor demo topics
    low_topic = (story_topic or "").lower()
    is_charger_topic = any(k in low_topic for k in ("charger", "kabel", "adaptor", "casan", "iphone", "mfi", "ugreen", "1 mm"))
    if is_charger_topic and DEMO_3D_ASSETS_DIR.exists():
        demo_map = {
            "circuit_danger": "cutaway_pcb.jpg",
            "voltage_flow": "powerstrip_xray.jpg",
            "gap_compare": "cutaway_pcb.jpg",
            "charging_curve": "iphone_charge.jpg",
            "share_cta": "iphone_charge.jpg",
        }
        fname = demo_map.get(motif)
        if fname:
            asset = DEMO_3D_ASSETS_DIR / fname
            if asset.exists():
                return _encode_file_data_uri(asset)

    return ""


async def _capture_3d_webgl_to_mp4_async(
    stage_html: Path,
    stage_config: Dict[str, Any],
    total_dur: float,
    audio_m4a: Path,
    out_mp4: Path,
    out_thumb: Path,
    story_id: str,
):
    chrome_bin = _find_chrome_binary()
    if not chrome_bin:
        raise RuntimeError("Google Chrome tidak ditemukan untuk 3D WebGL renderer.")

    port = _get_free_port()
    user_data_dir = tempfile.mkdtemp(prefix="smartclips_3d_")
    stage_url = stage_html.resolve().as_uri()

    chrome_cmd = [
        chrome_bin,
        "--headless=new",
        f"--remote-debugging-port={port}",
        f"--user-data-dir={user_data_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-networking",
        "--disable-extensions",
        "--window-size=540,960",
        "--enable-webgl",
        "--ignore-gpu-blocklist",
        "--use-gl=angle",
        "--use-angle=metal",
        stage_url,
    ]
    chrome_proc = subprocess.Popen(chrome_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ff_proc: Optional[subprocess.Popen] = None

    try:
        # Wait for DevTools WebSocket endpoint
        ws_url = None
        for _ in range(50):
            try:
                tabs = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=1).read())
                for t in tabs:
                    if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                        ws_url = t["webSocketDebuggerUrl"]
                        break
                if ws_url:
                    break
            except Exception:
                await asyncio.sleep(0.15)
        if not ws_url:
            raise RuntimeError("Gagal terhubung ke Chrome Headless WebGL DevTools.")

        async with websockets.connect(ws_url, max_size=30 * 1024 * 1024) as ws:
            req_id = 0

            async def cdp(method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
                nonlocal req_id
                req_id += 1
                my_id = req_id
                await ws.send(json.dumps({"id": my_id, "method": method, "params": params or {}}))
                while True:
                    msg = json.loads(await ws.recv())
                    if msg.get("id") == my_id:
                        return msg

            # Lock crisp 1080x1920 Retina viewport (540x960 @ 2x DPR!)
            await cdp("Emulation.setDeviceMetricsOverride", {
                "width": 540,
                "height": 960,
                "deviceScaleFactor": 2,
                "mobile": True,
            })

            # Wait until Three.js & initStage are loaded
            for _ in range(40):
                r = await cdp("Runtime.evaluate", {"expression": "typeof window.initStage === 'function' && typeof THREE !== 'undefined'"})
                if r.get("result", {}).get("result", {}).get("value") is True:
                    break
                await asyncio.sleep(0.1)

            cfg_json = json.dumps(stage_config, ensure_ascii=False)
            init_res = await cdp("Runtime.evaluate", {"expression": f"window.initStage({cfg_json})", "awaitPromise": True})
            if init_res.get("result", {}).get("exceptionDetails"):
                raise RuntimeError(f"3D Stage init error: {init_res['result']['exceptionDetails']}")

            # Launch FFmpeg receiving 1080x1920 JPEG frames directly on stdin!
            ff_cmd = [
                "ffmpeg", "-y",
                "-f", "image2pipe",
                "-vcodec", "mjpeg",
                "-framerate", str(RENDER_FPS),
                "-i", "-",
                "-i", str(audio_m4a),
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "20",
                "-pix_fmt", "yuv420p",
                "-r", str(RENDER_FPS),
                "-c:a", "copy",
                "-shortest",
                "-movflags", "+faststart",
                str(out_mp4),
            ]
            ff_proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            assert ff_proc.stdin is not None

            total_frames = max(RENDER_FPS * 3, int(round(total_dur * RENDER_FPS)))
            scenes_cfg = stage_config["scenes"]
            # Pick 4 visual inspection moments (Hook Cutaway, Flow X-Ray, 400-Unit Matrix, Product Showcase)
            flow_idx = min(len(scenes_cfg) - 1, 1)
            mid_idx = min(len(scenes_cfg) - 1, 3)
            prod_idx = max(0, len(scenes_cfg) - 2)
            snap_frames = {
                int(round((scenes_cfg[0]["t_start"] + min(2.2, scenes_cfg[0]["duration"] * 0.5)) * RENDER_FPS)): out_mp4.parent / "preview_hook.jpg",
                int(round((scenes_cfg[flow_idx]["t_start"] + scenes_cfg[flow_idx]["duration"] * 0.55) * RENDER_FPS)): out_mp4.parent / "preview_flow.jpg",
                int(round((scenes_cfg[mid_idx]["t_start"] + scenes_cfg[mid_idx]["duration"] * 0.65) * RENDER_FPS)): out_mp4.parent / "preview_mid.jpg",
                int(round((scenes_cfg[prod_idx]["t_start"] + scenes_cfg[prod_idx]["duration"] * 0.55) * RENDER_FPS)): out_mp4.parent / "preview_product.jpg",
            }
            thumb_frame_idx = int(round((scenes_cfg[0]["t_start"] + min(1.8, scenes_cfg[0]["duration"] * 0.45)) * RENDER_FPS))

            last_pct = 20
            for f_idx in range(total_frames):
                t_sec = f_idx / float(RENDER_FPS)
                await cdp("Runtime.evaluate", {"expression": f"window.renderFrame({t_sec:.4f})"})
                shot = await cdp("Page.captureScreenshot", {"format": "jpeg", "quality": 90})
                b64_img = shot.get("result", {}).get("data", "")
                if not b64_img:
                    continue
                jpg_bytes = base64.b64decode(b64_img)
                ff_proc.stdin.write(jpg_bytes)

                if f_idx == thumb_frame_idx:
                    out_thumb.write_bytes(jpg_bytes)
                if f_idx in snap_frames:
                    snap_frames[f_idx].write_bytes(jpg_bytes)

                if f_idx % (RENDER_FPS * 2) == 0:
                    pct = 22 + int((f_idx / total_frames) * 74)
                    if pct > last_pct:
                        last_pct = pct
                        update_explainer_story(
                            story_id,
                            progress=min(96, pct),
                            status_message=f"🎬 Render 3D WebGL 1080×1920 ({f_idx}/{total_frames} frame)...",
                        )

            ff_proc.stdin.close()
            ff_proc.wait(timeout=180)
            ff_err = ff_proc.stderr.read() if ff_proc.stderr else b""
            if ff_proc.returncode != 0:
                raise RuntimeError(f"FFmpeg 3D pipe error: {ff_err.decode('utf-8', errors='ignore')[-400:]}")
    finally:
        try:
            chrome_proc.terminate()
            chrome_proc.wait(timeout=5)
        except Exception:
            try:
                chrome_proc.kill()
            except Exception:
                pass
        shutil.rmtree(user_data_dir, ignore_errors=True)


def render_explainer_story_video(story_id: str) -> Dict[str, Any]:
    """
    Full End-to-End 3D WebGL + Word-by-Word Figma Box + Indonesian Edge-TTS Renderer!
    Produces a broadcast-ready 1080x1920 24fps MP4 completely locally (Rp0 cost).
    """
    story = get_explainer_story(story_id)
    if not story:
        raise ValueError("Explainer story tidak ditemukan")

    brand = get_brand_profile(story["brand_id"]) or {
        "id": "acc_tech",
        "name": "Tech & Gadget",
        "handle": "@kasustech.id",
        "bg_color": "#0B1120",
        "accent_color": "#38BDF8",
        "voice_name": "id-ID-ArdiNeural",
        "voice_rate": "+6%",
    }
    product = get_affiliate_product(story["product_id"]) if story.get("product_id") else None
    scenes = json.loads(story.get("scenes_json") or "[]")
    if not scenes:
        raise ValueError("Storyboard belum memiliki adegan")

    work_dir = STORIES_DIR / story_id
    work_dir.mkdir(parents=True, exist_ok=True)
    voice = brand.get("voice_name") or "id-ID-ArdiNeural"
    rate = brand.get("voice_rate") or "+6%"

    try:
        update_explainer_story(
            story_id,
            status="rendering",
            progress=8,
            status_message="🎙️ Membuat narasi suara Indonesia + timestamp kata-per-kata (Edge-TTS)...",
        )

        # 1. Generate per-scene Indonesian Voiceover + Exact WordBoundary Timestamps + Hybrid 3D Assets
        gemini_api_key = get_setting("gemini_api_key", "").strip()
        product_photo_uri = _encode_product_data_uri(product)
        story_topic_text = f"{story.get('topic', '')} {story.get('title', '')}"

        scene_mp3s: List[Tuple[Path, float]] = []
        stage_scenes: List[Dict[str, Any]] = []
        cursor = 0.0
        ai_img_count = 0

        for idx, sc in enumerate(scenes, start=1):
            mp3_path = work_dir / f"scene_{idx:02d}.mp3"
            narration = str(sc.get("narration") or sc.get("header_title") or "Edukasi penting hari ini.").strip()
            vo_dur, words = synthesize_scene_voiceover_and_words(narration, voice, rate, mp3_path)
            sc_dur = round(vo_dur + SCENE_PAUSE_SEC, 3)

            if gemini_api_key and (sc.get("visual_prompt") or "").strip() and (sc.get("visual_motif") or "").lower() != "grid_400":
                update_explainer_story(
                    story_id,
                    progress=min(17, 8 + idx),
                    status_message=f"🎨 Membuat visual 3D fotorealistis adegan {idx}/{len(scenes)} (Gemini Nano Banana 2.1)...",
                )

            img_uri = _resolve_scene_visual_asset(
                story_topic=story_topic_text,
                sc=sc,
                scene_idx=idx,
                work_dir=work_dir,
                gemini_api_key=gemini_api_key,
                has_product_photo=bool(product_photo_uri),
            )
            if img_uri:
                ai_img_count += 1

            scene_mp3s.append((mp3_path, sc_dur))
            sc_copy = dict(sc)
            sc_copy["t_start"] = round(cursor, 3)
            sc_copy["t_end"] = round(cursor + sc_dur, 3)
            sc_copy["duration"] = sc_dur
            sc_copy["words"] = words
            sc_copy["image_data_uri"] = img_uri
            stage_scenes.append(sc_copy)
            cursor += sc_dur

        update_explainer_story(
            story_id,
            progress=18,
            status_message=f"🎵 Mixing audio narasi + menyiapkan {ai_img_count} aset 3D fotorealistis + 3D WebGL...",
        )
        full_audio = work_dir / "full_audio.m4a"
        total_dur = _build_mixed_audio_track(scene_mp3s, full_audio)

        # 2. Build Stage Config JSON for Hybrid Photorealistic 3D + Three.js WebGL Renderer
        prod_payload = None
        if product:
            kp = []
            try:
                kp = json.loads(product.get("key_points_json") or "[]")
            except Exception:
                kp = []
            prod_payload = {
                "name": product.get("name", ""),
                "price_text": product.get("price_text", ""),
                "badge_text": product.get("badge_text", "CERTIFIED"),
                "key_points": kp,
                "image_data_uri": product_photo_uri,
            }

        stage_config = {
            "brand": {
                "name": brand.get("name", ""),
                "handle": brand.get("handle", "@kasustech.id"),
                "accent_color": brand.get("accent_color", "#38BDF8"),
                "bg_color": brand.get("bg_color", "#0B1120"),
            },
            "product": prod_payload,
            "scenes": stage_scenes,
        }

        out_mp4 = work_dir / f"{story_id}.mp4"
        out_thumb = work_dir / f"{story_id}_thumb.jpg"
        stage_html = FRONTEND_DIR / "explainer_stage.html"

        update_explainer_story(
            story_id,
            progress=22,
            status_message="🧊 Membuka Engine 3D WebGL (Three.js Metal GPU) & merender video 1080×1920...",
        )
        asyncio.run(
            _capture_3d_webgl_to_mp4_async(
                stage_html=stage_html,
                stage_config=stage_config,
                total_dur=total_dur,
                audio_m4a=full_audio,
                out_mp4=out_mp4,
                out_thumb=out_thumb,
                story_id=story_id,
            )
        )

        # Cleanup temporary intermediate WAVs
        for p in work_dir.glob("aud_*.wav"):
            p.unlink(missing_ok=True)
        (work_dir / "voice_all.wav").unlink(missing_ok=True)

        updated = update_explainer_story(
            story_id,
            status="completed",
            progress=100,
            status_message=f"Selesai! Video 3D WebGL + Tipografi Kata-per-Kata ({round(total_dur, 1)} dtk) siap upload!",
            video_path=str(out_mp4),
            thumbnail_path=str(out_thumb),
            duration=round(total_dur, 2),
        )
        return updated
    except Exception as exc:
        traceback.print_exc()
        update_explainer_story(
            story_id,
            status="failed",
            status_message=f"Render 3D gagal: {str(exc)[:180]}",
            error_message=str(exc),
        )
        raise
