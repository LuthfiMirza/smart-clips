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

# Strict Indonesian & English profanity / insult / SARA blocklist for brand-safe campaigns
BRAND_SAFE_FORBIDDEN_PATTERNS = [
    r"\[\s*__\s*\]",  # YouTube auto-censored profanity tag ([ __ ])
    r"\banjing\b", r"\banj[i1]ng\b", r"\btolol\b", r"\bgoblok\b", r"\bgoblog\b",
    r"\bbangsat\b", r"\bkentot\b", r"\bngentot\b", r"\bkontol\b", r"\bmemek\b",
    r"\bjembut\b", r"\bbajingan\b", r"\bjancok\b", r"\bjancuk\b", r"\bcuk\b", r"\basu\b",
    r"\bpantek\b", r"\bperek\b", r"\blonte\b", r"\bbabi\b", r"\bmonyet\b",
    r"\bpecun\b", r"\bpelacur\b", r"\bfuck\w*\b", r"\bsh[i1]t\b", r"\bbitch\w*\b",
    r"\bmotherfuck\w*\b", r"\bcunt\b", r"\bnigg\w*\b", r"\bretard\w*\b",
    r"\bsara\b", r"\brasis\b", r"\bcina\s+anjing\b", r"\bkafir\b",
    r"\bsetan\s+lu\b", r"\bbodoh\s+banget\b", r"\bidiot\b", r"\bgeblek\b",
    r"\bbego\b", r"\bpea\b", r"\bdungu\b", r"\bbacot\b",
]
_FORBIDDEN_REGEX = re.compile("|".join(BRAND_SAFE_FORBIDDEN_PATTERNS), re.IGNORECASE)

CAMPAIGN_PRESETS: Dict[str, Dict[str, Any]] = {
    "none": {
        "id": "none",
        "name": "Tanpa Campaign (Bebas)",
        "description": "Render standar tanpa watermark/outro campaign wajib.",
        "required_hashtags": [],
        "required_channel_keyword": "",
        "force_layout": None,
        "strict_brand_safe": False,
        "watermark_file": None,
        "watermark_drive_id": None,
        "watermark_width": 720,
        "watermark_y": 1380,
        "outro_file": None,
        "outro_drive_id": None,
        "caption_mentions": "",
        "rules_summary": [],
    },
    "motionklip_windah_gtavi": {
        "id": "motionklip_windah_gtavi",
        "name": "Motion Klip — Windah GTA VI (Wajib Rule)",
        "description": "100% patuh brief Motion Klip Windah Basudara GTA VI (Watermark tengah safe-zone, Outro resmi di akhir tanpa efek, Hashtag wajib urut, Filter anti-kata kasar).",
        "required_hashtags": [
            "#windahbasudara",
            "#GTAVI",
            "#windahGTAVI",
            "#motionklip",
            "#ezklip",
        ],
        "required_channel_keyword": "windah",
        "force_layout": "gaming_split",  # Wajib ada Gameplay + Windah!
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
        "rules_summary": [
            "Hanya Windah Basudara main GTA VI (Wajib Gameplay + Windah)",
            "Watermark Motion Klip di tengah Safe-Zone (bebas UI TikTok & anti-terpotong)",
            "Outro resmi GTAVI_OutroVideo.mov di AKHIR video (durasi penuh, TANPA efek/filter)",
            "Hashtag wajib urut: #windahbasudara #GTAVI #windahGTAVI #motionklip #ezklip",
            "Filter Brand-Safe: otomatis blokir kata kasar, hinaan, dan SARA",
        ],
    },
}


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
        "watermark_y": int(preset.get("watermark_y") or 1380),
        "outro_path": outro_path,
    }


def list_campaign_presets_status() -> List[Dict[str, Any]]:
    """Return all campaign presets with live asset availability status for the dashboard."""
    out = []
    for pid, p in CAMPAIGN_PRESETS.items():
        wm_ok = True if not p.get("watermark_file") else Path(p["watermark_file"]).exists()
        outro_ok = True if not p.get("outro_file") else Path(p["outro_file"]).exists()
        out.append({
            "id": pid,
            "name": p["name"],
            "description": p["description"],
            "required_hashtags": p["required_hashtags"],
            "strict_brand_safe": p["strict_brand_safe"],
            "force_layout": p["force_layout"],
            "watermark_ready": wm_ok,
            "outro_ready": outro_ok,
            "rules_summary": p["rules_summary"],
        })
    return out
