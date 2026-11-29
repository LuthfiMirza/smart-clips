"""GTA Visual HUD & Mission State Detector (OpenCV — 100% Local).
Detects Rockstar GTA V / GTA VI on-screen mission signals from video frames:
  1. Active Minimap GPS / Mission Markers (Red Main Quest, Green Side Quest, Yellow Route, Police Red/Blue Flash)
  2. Bottom-Center Rockstar Mission Objective Subtitles ("Go to the...", colored highlight words)
  3. Story Cutscene Letterbox Bars (cinematic 2.39:1 top/bottom black bars)
  4. Combat / Chase Visual Motion Intensity (rejects static pause/shop menus)
"""
from pathlib import Path
from typing import Any, Dict
import cv2
import numpy as np


def analyze_gta_mission_hud(
    video_path: Path,
    start_time: float = 0.0,
    end_time: float = 0.0,
    sample_count: int = 8,
) -> Dict[str, Any]:
    """
    Sample frames across [start_time, end_time] and compute visual GTA Mission HUD indicators.
    Fast: takes ~0.3-0.6s per clip slice.
    """
    default_res = {
        "is_active_mission": False,
        "has_objective_hud": False,
        "has_police_chase": False,
        "has_cutscene": False,
        "has_minimap_gps": False,
        "motion_score": 0.0,
        "hud_bonus": 0,
        "visual_tags": [],
    }
    if not video_path or not video_path.exists():
        return default_res

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return default_res

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    if total_frames <= 0:
        cap.release()
        return default_res

    f_start = max(0, int(start_time * fps))
    f_end = int(end_time * fps) if end_time > start_time else total_frames - 1
    f_end = min(total_frames - 1, max(f_start + 1, f_end))

    indices = np.linspace(f_start, f_end, max(3, sample_count), dtype=int)

    cutscene_hits = 0
    objective_hits = 0
    gps_hits = 0
    police_red_hits = 0
    police_blue_hits = 0
    motion_vals = []
    prev_small_gray = None

    for idx in indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
        ok, frame = cap.read()
        if not ok or frame is None:
            continue

        # Resize to standard 640x360 for fast consistent ROI math
        img = cv2.resize(frame, (640, 360))
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # 1. Motion energy across sampled frames (high for car chases / shootouts, ~0 for pause menu)
        if prev_small_gray is not None:
            diff = cv2.absdiff(gray, prev_small_gray)
            motion_vals.append(float(np.mean(diff)))
        prev_small_gray = gray

        # 2. Cinematic Cutscene Letterbox Detector (top 8% and bottom 8% nearly pure black)
        top_strip = gray[0:28, :]
        bot_strip = gray[332:360, :]
        if float(np.mean(top_strip)) < 12.0 and float(np.mean(bot_strip)) < 12.0 and float(np.mean(gray[60:300, :])) > 25.0:
            cutscene_hits += 1

        # 3. Bottom-Center GTA Mission Objective Subtitle ROI (x: 160..480, y: 295..345)
        # Rockstar objectives have crisp bright white text + saturated highlight words (yellow/pink/cyan/red)
        sub_roi_gray = gray[295:345, 160:480]
        sub_roi_hsv = hsv[295:345, 160:480]
        bright_white = (sub_roi_gray > 220) & (sub_roi_hsv[:, :, 1] < 45)
        colored_hl = (sub_roi_hsv[:, :, 1] > 110) & (sub_roi_hsv[:, :, 2] > 160)
        white_ratio = float(np.mean(bright_white))
        color_ratio = float(np.mean(colored_hl))
        # Crisp subtitle pixels occupy ~0.6%..12% of the bottom-center band
        if 0.005 <= white_ratio <= 0.14 and color_ratio >= 0.0015:
            objective_hits += 1

        # 4. Bottom-Left GTA Minimap ROI (x: 8..122, y: 278..350)
        mm_hsv = hsv[278:350, 8:122]
        h_ch, s_ch, v_ch = mm_hsv[:, :, 0], mm_hsv[:, :, 1], mm_hsv[:, :, 2]
        # Yellow/Gold Main Route (H: 18..36), Green Side Quest (H: 45..88), Pink/Magenta Mission (H: 140..170)
        yellow_gps = np.mean((h_ch >= 18) & (h_ch <= 36) & (s_ch > 120) & (v_ch > 150))
        green_side = np.mean((h_ch >= 45) & (h_ch <= 88) & (s_ch > 100) & (v_ch > 130))
        pink_mission = np.mean((h_ch >= 140) & (h_ch <= 172) & (s_ch > 100) & (v_ch > 140))
        if (yellow_gps > 0.006) or (green_side > 0.006) or (pink_mission > 0.004):
            gps_hits += 1

        # Police flashing red/blue in minimap
        red_pol = np.mean(((h_ch <= 10) | (h_ch >= 172)) & (s_ch > 150) & (v_ch > 150))
        blue_pol = np.mean((h_ch >= 100) & (h_ch <= 130) & (s_ch > 150) & (v_ch > 150))
        if red_pol > 0.015:
            police_red_hits += 1
        if blue_pol > 0.015:
            police_blue_hits += 1

    cap.release()

    avg_motion = float(np.mean(motion_vals)) if motion_vals else 0.0
    has_cutscene = cutscene_hits >= 2
    has_objective_hud = objective_hits >= 2
    has_minimap_gps = gps_hits >= 2
    has_police_chase = (police_red_hits >= 1 and police_blue_hits >= 1) or (police_red_hits >= 3)
    is_active_mission = has_objective_hud or has_cutscene or has_minimap_gps or has_police_chase

    tags = []
    bonus = 0
    if has_objective_hud:
        tags.append("HUD Objective Misi")
        bonus += 5
    if has_police_chase:
        tags.append("Minimap Kejaran Polisi")
        bonus += 5
    if has_minimap_gps:
        tags.append("Rute GPS Misi/Side Quest")
        bonus += 3
    if has_cutscene:
        tags.append("Cutscene Story")
        bonus += 4
    if avg_motion >= 18.0:
        tags.append("Aksi/Gerak Cepat")
        bonus += 2

    return {
        "is_active_mission": is_active_mission,
        "has_objective_hud": has_objective_hud,
        "has_police_chase": has_police_chase,
        "has_cutscene": has_cutscene,
        "has_minimap_gps": has_minimap_gps,
        "motion_score": round(avg_motion, 1),
        "hud_bonus": min(10, bonus),
        "visual_tags": tags,
    }
