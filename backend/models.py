"""Pydantic Schemas for Smart-Clips AI API & Gemini Structured Output."""
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class FacecamBox(BaseModel):
    x: float = Field(0.72, ge=0.0, le=1.0, description="Normalized left X (0..1)")
    y: float = Field(0.62, ge=0.0, le=1.0, description="Normalized top Y (0..1)")
    w: float = Field(0.26, ge=0.05, le=1.0, description="Normalized width (0..1)")
    h: float = Field(0.34, ge=0.05, le=1.0, description="Normalized height (0..1)")


class InspectURLRequest(BaseModel):
    youtube_url: str


class CreateProjectRequest(BaseModel):
    youtube_url: str
    content_type: str = Field("auto", description="auto | podcast | gaming | gta_mission")
    campaign_preset: str = Field("none", description="none | motionklip_windah_gtavi")
    layout_mode: str = Field("auto", description="auto | podcast | gaming_split | blur_canvas")
    subtitle_style: str = Field("karaoke_yellow", description="karaoke_yellow | karaoke_green | neon_cyan | clean_white | none")
    facecam_preset: str = Field("auto", description="auto | bottom_right | bottom_left | top_right | top_left | custom")
    facecam_box: Optional[FacecamBox] = None
    clip_count: int = Field(5, ge=1, le=15)
    min_duration: int = Field(20, ge=10, le=90)
    max_duration: int = Field(65, ge=15, le=180)
    hook_banner: bool = True
    max_video_minutes: Optional[int] = Field(None, description="Optional limit in minutes for very long VODs")


class StartLiveMonitorRequest(BaseModel):
    youtube_url: str
    content_type: str = Field("gaming", description="podcast | gaming")
    layout_mode: str = Field("gaming_split", description="podcast | gaming_split | blur_canvas")
    subtitle_style: str = "karaoke_yellow"
    facecam_preset: str = "auto"
    facecam_box: Optional[FacecamBox] = None
    chunk_seconds: int = Field(180, ge=60, le=600)
    auto_clip_threshold: int = Field(75, ge=50, le=99)
    auto_post: bool = False


class UpdateClipRequest(BaseModel):
    title: Optional[str] = None
    hook_text: Optional[str] = None
    caption: Optional[str] = None
    hashtags: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    layout_mode: Optional[str] = None
    subtitle_style: Optional[str] = None
    facecam_box: Optional[FacecamBox] = None
    rerender: bool = False


class PublishClipRequest(BaseModel):
    platforms: List[str] = Field(..., description="List containing 'tiktok' and/or 'instagram'")
    caption_override: Optional[str] = None
    privacy_level: Optional[str] = "PUBLIC_TO_EVERYONE"


class SettingsUpdateRequest(BaseModel):
    settings: Dict[str, str]


# ---- Structured Output Schemas for Gemini AI Viral Director ----

class HighlightCandidate(BaseModel):
    start_time: float = Field(..., description="Start timestamp in seconds (must align to sentence start)")
    end_time: float = Field(..., description="End timestamp in seconds (20 to 65 seconds after start_time)")
    title: str = Field(..., description="Catchy short Indonesian/original viral title (max 60 chars)")
    hook_text: str = Field(..., description="Punchy 3-6 word upper banner hook text to stop scrolling")
    caption: str = Field(..., description="Engaging social media caption for TikTok and Instagram Reels")
    hashtags: List[str] = Field(..., description="5 to 8 relevant viral hashtags without # prefix or with #")
    virality_score: int = Field(..., ge=1, le=100, description="Predicted virality score from 1 to 100")
    category: str = Field(..., description="Category: funny, hype, clutch, debate, insight, emotional, reaction")
    reason: str = Field(..., description="Brief explanation why this clip will perform well on TikTok/IG Reels")


class HighlightPlan(BaseModel):
    detected_content_type: str = Field(..., description="'podcast' or 'gaming' based on transcript & energy")
    summary: str = Field(..., description="1-sentence summary of the video content")
    clips: List[HighlightCandidate] = Field(..., description="Ranked list of best viral clip moments")


# ---- AI Documentary & Affiliate Studio Models ----

class BrandProfileUpdate(BaseModel):
    name: Optional[str] = None
    handle: Optional[str] = None
    niche: Optional[str] = None
    description: Optional[str] = None
    bg_color: Optional[str] = None
    accent_color: Optional[str] = None
    voice_name: Optional[str] = None
    voice_rate: Optional[str] = None
    affiliate_enabled: Optional[int] = None
    default_hashtags: Optional[str] = None


class CreateBrandProfileRequest(BaseModel):
    name: str
    handle: str
    niche: str = "tech"
    description: str = ""
    bg_color: str = "#0B1120"
    accent_color: str = "#FACC15"
    voice_name: str = "id-ID-ArdiNeural"
    voice_rate: str = "+5%"
    affiliate_enabled: int = 1
    default_hashtags: str = "#cerita #edukasi #fyp"


class StoryScene(BaseModel):
    scene_no: int = Field(..., ge=1, le=20)
    scene_type: str = Field(..., description="'illustration' | 'dossier' | 'timeline' | 'product_showcase'")
    header_title: str = Field(..., description="Short bold uppercase documentary header (e.g. 'KASUS NYATA', 'ANALISIS TEKNIS')")
    header_subtitle: str = Field(..., description="Short typewriter subheader (e.g. 'FAKTA LAPANGAN · INDONESIA')")
    narration: str = Field(..., description="Natural dramatic Indonesian narrator lines for this scene (12-22 words)")
    bullet_points: List[str] = Field(default_factory=list, description="2-4 short facts for dossier/timeline/product cards")
    visual_motif: str = Field("city_night", description="SVG motif fallback: house_night | tech_device | health_body | shield_home | dossier_doc | timeline_cards | warning_spark | product_spot")
    visual_prompt: str = Field("", description="English 2D flat editorial illustration prompt for Gemini Nano Banana 2.1")


class StoryboardPlan(BaseModel):
    title: str = Field(..., description="Catchy documentary title in Indonesian")
    hook_summary: str = Field(..., description="1-sentence opening hook")
    caption: str = Field(..., description="Engaging social media caption with source note & soft CTA")
    hashtags: List[str] = Field(..., description="5 to 8 relevant hashtags")
    scenes: List[StoryScene] = Field(..., description="Ordered list of 6 to 10 documentary scenes")


class GenerateStoryboardRequest(BaseModel):
    brand_id: str
    topic: str
    reference_notes: str = ""
    product_id: Optional[str] = None
    scene_count: int = Field(8, ge=4, le=12)
    visual_mode: str = Field("auto_hybrid", description="auto_hybrid | dossier_vector | ai_illustrations")


class UpdateStoryScenesRequest(BaseModel):
    title: Optional[str] = None
    caption: Optional[str] = None
    hashtags: Optional[str] = None
    visual_mode: Optional[str] = None
    voice_name: Optional[str] = None
    voice_rate: Optional[str] = None
    scenes: Optional[List[StoryScene]] = None


