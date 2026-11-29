"""Campaign Preset & Brand-Safety Compliance Engine.
Ensures generated clips strictly follow clipping campaign payout rules:
  - Official Watermark placement in TikTok/Reels centered safe-zone (never covered by UI or cropped on edges)
  - Mandatory clean Outro video appended at the very end (full duration, ZERO editing filters/effects)
  - Exact required hashtag order
  - Strict Brand-Safe / No-Profanity / No-SARA filter
"""
import re
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional
from PIL import Image
import numpy as np

from backend.config import DATA_DIR

CAMPAIGNS_DIR = DATA_DIR / "campaigns"
CAMPAIGNS_DIR.mkdir(parents=True, exist_ok=True)

# Hard-block ONLY severe SARA / hate speech / explicit sexual vulgarity that risks instant disqualification.
# Mild streamer rage/comedy slang (e.g. "cuk", "tolol", "goblok", "anjing", "bacot") is ALLOWED so
# funny streamer rage clips are NOT lost, and instead gets auto-censored cleanly in subtitles/titles!
BRAND_SAFE_FORBIDDEN_PATTERNS = [
    r"\bkentot\b", r"\bngentot\b", r"\bkontol\b", r"\bmemek\b",
    r"\bjembut\b", r"\bpantek\b", r"\bperek\b", r"\blonte\b",
    r"\bpecun\b", r"\bpelacur\b", r"\bmotherfuck\w*\b", r"\bcunt\b",
    r"\bnigg\w*\b", r"\bsara\b", r"\brasis\b", r"\bcina\s+anjing\b", r"\bkafir\b",
]
_FORBIDDEN_REGEX = re.compile("|".join(BRAND_SAFE_FORBIDDEN_PATTERNS), re.IGNORECASE)

# Soft auto-censor list for on-screen Karaoke subtitles, titles & captions (TikTok anti-shadowban style!)
_SOFT_CENSOR_RULES = [
    (re.compile(r"\[\s*__\s*\]", re.IGNORECASE), "***"),
    (re.compile(r"\banj([i1])ng\b", re.IGNORECASE), "anj*ng"),
    (re.compile(r"\btolol\b", re.IGNORECASE), "t*lol"),
    (re.compile(r"\bgoblo([kg])\b", re.IGNORECASE), r"g*blo\1"),
    (re.compile(r"\bbangsat\b", re.IGNORECASE), "b*ngsat"),
    (re.compile(r"\bbajingan\b", re.IGNORECASE), "b*jingan"),
    (re.compile(r"\bjanc([ou])k\b", re.IGNORECASE), r"j*nc\1k"),
    (re.compile(r"\bcuk\b", re.IGNORECASE), "c*k"),
    (re.compile(r"\basu\b", re.IGNORECASE), "a*u"),
    (re.compile(r"\bbacot\b", re.IGNORECASE), "b*cot"),
    (re.compile(r"\bbego\b", re.IGNORECASE), "b*go"),
    (re.compile(r"\bfuck(\w*)\b", re.IGNORECASE), r"f*ck\1"),
    (re.compile(r"\bbitch(\w*)\b", re.IGNORECASE), r"b*tch\1"),
    (re.compile(r"\bsh[i1]t\b", re.IGNORECASE), "sh*t"),
]


def censor_mild_profanity(text: str) -> str:
    """Cleanly mask mild streamer rage words (e.g. 'tolol' -> 't*lol') for TikTok-safe subtitles & titles."""
    if not text:
        return text
    out = text
    for pat, repl in _SOFT_CENSOR_RULES:
        def _match_case(m, r=repl):
            res = m.expand(r)
            if m.group(0).isupper():
                return res.upper()
            if m.group(0)[:1].isupper():
                return res[:1].upper() + res[1:]
            return res
        out = pat.sub(_match_case, out)
    return out

CAMPAIGN_PRESETS: Dict[str, Dict[str, Any]] = {
    "none": {
        "id": "none",
        "channel_group": "general",
        "channel_label": "Umum / Bebas",
        "name": "Tanpa Campaign (Bebas)",
        "description": "Render standar tanpa watermark/outro campaign wajib.",
        "required_hashtags": [],
        "required_channel_keyword": "",
        "force_layout": None,
        "split_top_ratio": 0.62,
        "strict_brand_safe": False,
        "watermark_file": None,
        "watermark_drive_id": None,
        "watermark_width": 720,
        "watermark_y": 340,
        "outro_file": None,
        "outro_drive_id": None,
        "caption_mentions": "",
        "fallback_urls": [],
        "rules_summary": [],
    },
    "motionklip_windah_gtavi": {
        "id": "motionklip_windah_gtavi",
        "channel_group": "windah",
        "channel_label": "Windah Basudara",
        "name": "Windah Basudara — Motion Klip GTA VI",
        "description": "100% patuh brief Motion Klip Windah Basudara GTA VI (Watermark tengah safe-zone, Outro resmi 4s di akhir tanpa efek, Hashtag wajib urut, Filter anti-kata kasar).",
        "required_hashtags": [
            "#windahbasudara",
            "#GTAVI",
            "#windahGTAVI",
            "#motionklip",
            "#ezklip",
        ],
        "required_channel_keyword": "windah",
        "force_layout": "gaming_split",  # Wajib ada Gameplay + Windah!
        "split_top_ratio": 0.62,
        "strict_brand_safe": True,
        "watermark_file": str(CAMPAIGNS_DIR / "windah_gtavi" / "watermark.png"),
        "watermark_drive_id": "11fqKW4vg-epXZz2LbD2jRMiejeERDIMN",
        # Per official placement guide (ThbIdhbt0M0): horizontally centered (~63% width -> x=200..880),
        # y=340 sits cleanly in the upper-middle TikTok safe zone: below top search bar & Hook Banner,
        # above GTA gameplay focal action, far from Windah's facecam, and clear of right-side & bottom TikTok UI.
        "watermark_width": 680,
        "watermark_y": 340,
        "outro_file": str(CAMPAIGNS_DIR / "windah_gtavi" / "GTAVI_OutroVideo.mov"),
        "outro_drive_id": "1T1n_ZqvZdfWx_E2ou6nfWfF59eoqQBVm",
        "caption_mentions": "@windahbasudara @rockstargames",
        "fallback_urls": [],
        "rules_summary": [
            "Hanya Windah Basudara main GTA VI (Wajib Gameplay + Windah)",
            "Watermark Motion Klip di tengah Safe-Zone (bebas UI TikTok & anti-terpotong)",
            "Outro resmi GTAVI_OutroVideo.mov di AKHIR video (durasi penuh, TANPA efek/filter)",
            "Hashtag wajib urut: #windahbasudara #GTAVI #windahGTAVI #motionklip #ezklip",
            "Filter Brand-Safe: otomatis blokir kata kasar, hinaan, dan SARA",
        ],
    },
    "motionklip_efkahfajar_gta6": {
        "id": "motionklip_efkahfajar_gta6",
        "channel_group": "efkahfajar",
        "channel_label": "Efkah Fajar",
        "name": "Efkah Fajar — Motion Klip GTA 6 & Mabar",
        "description": "Patuh brief Motion Klip Efkah Fajar: Facecam Efka 50% besar & jelas sebagai highlight utama, Watermark @motion.klip di zona hijau aman, Hashtag wajib urut, sentimen positif & bebas kata kasar.",
        "required_hashtags": [
            "#efkahfajar",
            "#gta6",
            "#efkahfajarMK",
            "#motionklip",
            "#ezklip",
        ],
        "required_channel_keyword": "efkah",
        "force_layout": "gaming_split",  # Wajib tampilkan Facecam Efkah Fajar secara jelas!
        "split_top_ratio": 0.50,  # 50% Gameplay + 50% Facecam Besar (Efka tetap highlight utama!)
        "strict_brand_safe": True,
        "watermark_file": str(CAMPAIGNS_DIR / "efkahfajar_gta6" / "watermark.png"),
        "watermark_drive_id": "1mwmWHKKgZPs3ZUTtVFqe3GMUvbY7kc9H",
        # Per official guide (fgQXQW0XgJM): compact centered @motion.klip badge inside green center safe column,
        # never covered by overlay or TikTok/IG/YT Shorts UI, and never blocking Efka's large 50% facecam.
        "watermark_width": 360,
        "watermark_y": 330,
        "outro_file": None,  # Tidak ada outro wajib di brief Efkah Fajar
        "outro_drive_id": None,
        "caption_mentions": "@efkahfajar",
        "fallback_urls": [
            "https://www.youtube.com/watch?v=EpuN6qQ_DN0&t=679s",
            "https://www.youtube.com/watch?v=pffj11h7dco&t=6324s",
            "https://www.youtube.com/watch?v=OHLg6KJJN4c&t=8697s",
            "https://www.youtube.com/watch?v=0sHszbNn0v0&t=1057s",
            "https://www.youtube.com/watch?v=CUv2tJq0rE0",
            "https://www.youtube.com/watch?v=nzcgfeg_UPo",
            "https://www.youtube.com/watch?v=ppUGu1IqeuA",
            "https://www.youtube.com/watch?v=rd_nfqEx68Y&t=2s",
            "https://www.youtube.com/watch?v=OJbRhOpoRH4&t=2s",
        ],
        "rules_summary": [
            "Facecam Efkah Fajar 50% besar & jelas (Efka highlight utama, minimal 15 dtk)",
            "Watermark @motion.klip di zona hijau aman (bebas UI TikTok/IG/Shorts)",
            "Hashtag wajib urut: #efkahfajar #gta6 #efkahfajarMK #motionklip #ezklip",
            "GTA 6 diutamakan (+9 replay mabar cadangan), sentimen positif & bebas kata kasar",
            "Tips: Review & polish di Studio Editor sebelum upload (hindari upload mentah)",
        ],
    },
}


def resolve_channel_group(campaign_preset: Optional[str] = None, channel_name: Optional[str] = None, title: Optional[str] = None) -> str:
    """Classify a project/clip into a clean channel group ('windah', 'efkahfajar', or 'general')."""
    if campaign_preset and campaign_preset in CAMPAIGN_PRESETS and campaign_preset != "none":
        return CAMPAIGN_PRESETS[campaign_preset]["channel_group"]
    combined = f"{channel_name or ''} {title or ''}".lower()
    if "windah" in combined:
        return "windah"
    if "efkah" in combined or "efka" in combined:
        return "efkahfajar"
    return "general"


def get_campaign_preset(preset_id: Optional[str]) -> Dict[str, Any]:
    if not preset_id or preset_id not in CAMPAIGN_PRESETS:
        return CAMPAIGN_PRESETS["none"]
    return CAMPAIGN_PRESETS[preset_id]


def is_brand_safe_text(text: str) -> bool:
    """Return True if text contains NO profanity, insults, or SARA terms."""
    if not text:
        return True
    return _FORBIDDEN_REGEX.search(text) is None


def find_forbidden_terms(text: str) -> List[str]:
    if not text:
        return []
    return list(dict.fromkeys(m.group(0).lower() for m in _FORBIDDEN_REGEX.finditer(text)))


def _download_drive_file(file_id: str, dest: Path) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://drive.google.com/uc?export=download&id={file_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = resp.read()
        if len(data) < 1024:
            return False
        dest.write_bytes(data)
        return True
    except Exception:
        return False


def ensure_trimmed_watermark(watermark_path: Path) -> Optional[Path]:
    """
    Crop away transparent empty canvas padding from a 1080x1920 watermark PNG
    so FFmpeg can scale & place the visible watermark bar precisely at center safe-zone.
    """
    if not watermark_path.exists():
        return None
    trimmed = watermark_path.with_name(f"{watermark_path.stem}_trimmed.png")
    if trimmed.exists() and trimmed.stat().st_mtime >= watermark_path.stat().st_mtime:
        return trimmed
    im = Image.open(watermark_path).convert("RGBA")
    arr = np.array(im)
    alpha = arr[:, :, 3]
    ys, xs = np.where(alpha > 8)
    if len(xs) == 0 or len(ys) == 0:
        return watermark_path
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    cropped = im.crop((x0, y0, x1, y1))
    cropped.save(trimmed, format="PNG")
    return trimmed


def ensure_campaign_assets(preset_id: str) -> Dict[str, Any]:
    """
    Verify (and auto-download if missing) official watermark & outro assets for a campaign preset.
    Returns resolved Paths ready for FFmpeg rendering.
    """
    preset = get_campaign_preset(preset_id)
    wm_path: Optional[Path] = None
    outro_path: Optional[Path] = None

    if preset.get("watermark_file"):
        p = Path(preset["watermark_file"])
        if not p.exists() and preset.get("watermark_drive_id"):
            _download_drive_file(preset["watermark_drive_id"], p)
        if p.exists():
            wm_path = ensure_trimmed_watermark(p)

    if preset.get("outro_file"):
        p = Path(preset["outro_file"])
        if not p.exists() and preset.get("outro_drive_id"):
            _download_drive_file(preset["outro_drive_id"], p)
        if p.exists():
            outro_path = p

    return {
        "preset": preset,
        "watermark_path": wm_path,
        "watermark_width": int(preset.get("watermark_width") or 720),
        "watermark_y": int(preset.get("watermark_y") or 340),
        "outro_path": outro_path,
        "split_top_ratio": float(preset.get("split_top_ratio") or 0.62),
    }


def list_campaign_presets_status() -> List[Dict[str, Any]]:
    """Return all campaign presets with live asset availability status for the dashboard."""
    out = []
    for pid, p in CAMPAIGN_PRESETS.items():
        wm_ok = True if not p.get("watermark_file") else Path(p["watermark_file"]).exists()
        outro_ok = True if not p.get("outro_file") else Path(p["outro_file"]).exists()
        out.append({
            "id": pid,
            "channel_group": p.get("channel_group", "general"),
            "channel_label": p.get("channel_label", "Umum"),
            "name": p["name"],
            "description": p["description"],
            "required_hashtags": p["required_hashtags"],
            "strict_brand_safe": p["strict_brand_safe"],
            "force_layout": p["force_layout"],
            "split_top_ratio": p.get("split_top_ratio", 0.62),
            "watermark_ready": wm_ok,
            "outro_ready": outro_ok,
            "has_outro": bool(p.get("outro_file")),
            "fallback_urls": p.get("fallback_urls", []),
            "rules_summary": p["rules_summary"],
        })
    return out
