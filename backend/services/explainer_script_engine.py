"""AI Explainer & Soft-Affiliate Storyboard Engine (@hasyaapp Style).
Generates 6-8 scene structured storyboards:
  80% Factual / Technical / Data-Driven Hook & Explanation -> 20% Natural Soft Affiliate Product Bridge -> Share CTA!
Works both 100% locally (0 Rupiah) and upgraded via Google Gemini 4 Hydrogen Structured Output.
"""
import json
from typing import Any, Dict, List, Optional

from google import genai
from backend.models import StoryboardPlan, StoryScene


def _build_local_explainer_storyboard(
    topic: str,
    brand: Dict[str, Any],
    product: Optional[Dict[str, Any]] = None,
    reference_notes: str = "",
) -> StoryboardPlan:
    """High-craft local @hasyaapp-style storyboard generator (zero API key required)."""
    low = f"{topic} {reference_notes}".lower()
    handle = brand.get("handle") or "@kasustech.id"
    niche = (brand.get("niche") or "tech").lower()
    use_aff = bool(product) and int(brand.get("affiliate_enabled", 1)) == 1

    p_name = (product or {}).get("name") or "Produk Bersertifikat Resmi"
    p_price = (product or {}).get("price_text") or ""
    p_url = (product or {}).get("affiliate_url") or ""
    p_points: List[str] = []
    if product and product.get("key_points_json"):
        try:
            p_points = json.loads(product["key_points_json"])
        except Exception:
            p_points = []
    if not p_points:
        p_points = [
            "Dilengkapi proteksi keamanan berlapis & sertifikasi resmi",
            "Material aman untuk pemakaian jangka panjang harian",
            "Rekomendasi pilihan terbaik di kelas harganya",
        ]

    # Bespoke Flagship Template: Charger / Kabel / Adaptor (Exact @hasyaapp flow!)
    if any(k in low for k in ("charger", "kabel", "adaptor", "casan", "iphone", "mfi", "ugreen")):
        scenes: List[StoryScene] = [
            StoryScene(
                scene_no=1,
                scene_type="hook",
                header_title="BAHAYA CELAH 1 MM",
                header_subtitle="TEARDOWN CHARGER PALSU",
                narration="Charger HP palsu kelihatan mirip aslinya, padahal cuma dipisah celah 1 milimeter dari listrik 300 volt lebih!",
                highlight_word="palsu",
                stat_value="300 V+",
                stat_label="Tegangan tinggi tepat di dekat kabel HP kamu",
                visual_motif="circuit_danger",
                visual_prompt=(
                    "Photorealistic 3D Blender Octane dark-studio macro hardware teardown render, Apple keynote style. "
                    "A sleek glossy white rounded smartphone wall charger floating in mid-air with its outer shell cleanly "
                    "exploded open vertically, revealing a hyper-detailed dark green PCB with wound copper transformer coils, "
                    "black capacitors, and a silver-pinned silicon microchip. Subtle warm orange glow on the left high-voltage "
                    "side and cool blue glow on the right side. Seamless deep matte dark charcoal #090c12 background, centered "
                    "in middle third of vertical 9:16 frame with generous empty dark top and bottom space. Strictly no text or logos."
                ),
            ),
            StoryScene(
                scene_no=2,
                scene_type="setup",
                header_title="CARA KERJA CHARGER",
                header_subtitle="220 V AC -> 311 V -> 5 V DC",
                narration="Tugas charger itu ngubah listrik rumah 220 volt jadi 5 volt aman, tapi di dalamnya tegangan sempat naik sampai 311 volt.",
                highlight_word="311",
                stat_value="311 V",
                stat_label="Lonjakan tegangan internal sebelum diturunkan ke 5V",
                visual_motif="voltage_flow",
                visual_prompt=(
                    "Photorealistic 3D Blender Octane dark-studio product render. A sleek matte-white minimalist power strip "
                    "on a dark charcoal desk with a frosted translucent rounded USB-C charger plugged in, revealing glowing "
                    "warm copper transformer coils inside and a crisp white braided USB-C cable curving upward. Seamless deep "
                    "matte dark charcoal #090c12 background, centered in middle third of 9:16 frame. Strictly no text or labels."
                ),
            ),
            StoryScene(
                scene_no=3,
                scene_type="comparison",
                header_title="STANDAR JARAK AMAN",
                header_subtitle="TEARDOWN KEN SHIRRIFF",
                narration="Aturan amannya sisi tegangan tinggi harus dipisah 4 sampai 6 milimeter, tapi charger palsu rata-rata cuma 1 milimeter!",
                highlight_word="1 milimeter",
                compare_left="Charger Palsu\nCelah ± 1 mm\nRawan loncat setrum",
                compare_right="Standar Resmi\nCelah 4 - 6 mm\nIsolasi 3 lapis aman",
                stat_value="1 mm vs 6 mm",
                stat_label="Selisih tipis yang menentukan aman atau nyetrum",
                visual_motif="gap_compare",
                visual_prompt=(
                    "Photorealistic 3D macro hardware engineering render of two smartphone charger circuit boards side by side "
                    "on a dark charcoal #090c12 studio background: left board shows cramped components with warm orange danger "
                    "glow and tiny gap, right board shows clean wide green isolation barrier with cool emerald glow. Centered "
                    "in middle third of 9:16 portrait frame. Strictly no text, no numbers, no labels."
                ),
            ),
            StoryScene(
                scene_no=4,
                scene_type="stat_grid",
                header_title="TES LAB UL · 400 UNIT",
                header_subtitle="PENGUJIAN ISOLASI LISTRIK",
                narration="Lembaga penguji UL pernah mengetes 400 charger palsu, dan yang lolos tes isolasi cuma 3 unit saja. 12 di antaranya berisiko setrum mematikan!",
                highlight_word="400",
                stat_value="3 / 400",
                stat_label="Cuma 3 unit lolos tes isolasi · 12 berisiko fatal",
                visual_motif="grid_400",
                visual_prompt="",
            ),
            StoryScene(
                scene_no=5,
                scene_type="tech_curve",
                header_title="USB POWER DELIVERY",
                header_subtitle="CHARGING PINTAR & AWET",
                narration="Charger bersertifikat pintar mengatur daya: isi 50 persen dalam 30 menit, lalu otomatis melambat lewat 80 persen biar baterai awet.",
                highlight_word="50 persen",
                stat_value="50% · 30 mnt",
                stat_label="Fast charging aman tanpa bikin baterai cepat drop",
                visual_motif="charging_curve",
                visual_prompt=(
                    "Photorealistic 3D Blender Octane dark-studio render of a sleek dark titanium flagship smartphone angled "
                    "on a matte charcoal desk, plugged into a clean white USB-C cable with a subtle emerald-cyan rim glow around "
                    "the charging port, dark minimalist abstract wallpaper. Seamless #090c12 background, centered in middle third "
                    "of 9:16 portrait frame. Strictly no text, numbers, or icons."
                ),
            ),
        ]
        if use_aff:
            price_phrase = f" dengan harga sekitar {p_price}" if p_price else ""
            scenes.append(
                StoryScene(
                    scene_no=6,
                    scene_type="product_showcase",
                    header_title="SOLUSI AMAN & BERSERTIFIKAT",
                    header_subtitle=f"{(product or {}).get('badge_text') or 'MFi CERTIFIED'}",
                    narration=f"Contohnya {p_name}. Ada chip pelindung korsleting, tegangan lebih, dan panas{price_phrase}.",
                    highlight_word=p_name.split()[0],
                    stat_value=p_price or "Cek Keranjang",
                    stat_label=p_name,
                    bullet_points=p_points[:3],
                    visual_motif="product_card",
                    visual_prompt=(
                        f"Photorealistic 3D luxury dark-studio product photography of a sleek compact rounded 20W USB-C GaN "
                        f"fast charger cube next to a neatly coiled white braided charging cable on a dark matte circular studio "
                        f"pedestal with soft cyan rim lighting, seamless #090c12 background, centered in middle third of 9:16 frame, "
                        f"strictly no text or watermarks."
                    ),
                )
            )
        scenes.append(
            StoryScene(
                scene_no=len(scenes) + 1,
                scene_type="cta",
                header_title="BEDANYA DI DALAM",
                header_subtitle=handle,
                narration="Dari luar memang persis sama, bedanya ada di celah 1 milimeter yang gak pernah kamu lihat. Follow dan kirim ke temenmu ya!",
                highlight_word="Follow",
                stat_value="FOLLOW & SHARE",
                stat_label="Kirim ke teman yang masih pakai charger abal-abal",
                visual_motif="share_cta",
                visual_prompt=(
                    "Photorealistic 3D dark-studio hero render of a sleek dark titanium smartphone resting beside a clean white "
                    "rounded fast charger on a dark charcoal desk with refined cool blue rim lighting, seamless #090c12 background, "
                    "centered in middle third of 9:16 frame, strictly no text."
                ),
            )
        )
        caption = (
            f"Charger palsu BAHAYA! ⚡ Dari 400 unit yang dites UL, cuma 3 yang lolos tes isolasi.\n"
            + (f"Rekomendasi aman: {p_name} ({p_price}) — cek Keranjang Kuning / link bio! 🛒\n" if use_aff else "")
            + f"Kirim ke temanmu yang masih nge-charge pakai charger abal-abal! 👇\n"
            + (f"Link produk: {p_url}" if p_url and use_aff else "")
        ).strip()
        tags = ["#chargerpalsu", "#edukasitech", "#tipsgadget", "#iphone", "#keranjangkuning", "#fyp"]
        return StoryboardPlan(
            title=f"Bahaya Celah 1 mm Charger Palsu → {p_name}" if use_aff else "Bahaya Celah 1 mm Charger Palsu!",
            hook_summary="Charger HP palsu cuma dipisah 1 mm dari listrik 300V+!",
            caption=caption,
            hashtags=tags,
            scenes=scenes,
        )

    # Generic High-Craft @hasyaapp Explainer for ANY topic (Tech, Health, Home, News)
    clean_topic = topic.strip()
    key_focus = clean_topic.split()[0] if clean_topic else "Fakta"
    studio_suffix = (
        "Photorealistic 3D Blender Octane dark-studio render, Apple keynote aesthetic, seamless deep matte dark charcoal "
        "#090c12 background, centered in middle third of vertical 9:16 portrait frame with generous empty dark top and "
        "bottom space for UI typography, subtle cool rim lighting. Strictly no text, no words, no numbers, no watermarks."
    )
    scenes = [
        StoryScene(
            scene_no=1,
            scene_type="hook",
            header_title="FAKTA TERSEMBUNYI",
            header_subtitle=f"{niche.upper()} EXPLAINER · {handle}",
            narration=f"Banyak orang belum sadar bahaya di balik {clean_topic}, padahal efeknya terjadi pelan-pelan setiap hari!",
            highlight_word=key_focus,
            stat_value="FAKTA #1",
            stat_label=clean_topic[:44],
            visual_motif="circuit_danger",
            visual_prompt=f"Macro 3D exploded cutaway hardware/object visualization representing '{clean_topic}', dramatic warm amber danger accent on one side and cool blue lighting on the other. {studio_suffix}",
        ),
        StoryScene(
            scene_no=2,
            scene_type="setup",
            header_title="CARA KERJANYA",
            header_subtitle="ALUR PROSES DI BALIK LAYAR",
            narration=f"Secara teknis, masalah pada {clean_topic} dimulai saat standar keamanan dipotong demi harga jual yang jauh lebih murah.",
            highlight_word="standar",
            stat_value="3 TAHAP",
            stat_label="Dari pemakaian biasa jadi risiko jangka panjang",
            visual_motif="voltage_flow",
            visual_prompt=f"Translucent x-ray 3D studio cutaway showing the internal mechanism and energy/material flow of '{clean_topic}' with subtle glowing core. {studio_suffix}",
        ),
        StoryScene(
            scene_no=3,
            scene_type="comparison",
            header_title="PALSU VS STANDAR RESMI",
            header_subtitle="PERBANDINGAN KUALITAS",
            narration="Kalau dibongkar, produk abal-abal memangkas material pelindung, sedangkan produk resmi memakai proteksi berlapis.",
            highlight_word="proteksi",
            compare_left="Versi Abal-Abal\nTanpa proteksi\nCepat rusak & bahaya",
            compare_right="Standar Resmi\nLolos uji lab\nAman jangka panjang",
            stat_value="BEDA JAUH",
            stat_label="Tampilan luar mirip, kualitas dalam berbeda total",
            visual_motif="gap_compare",
            visual_prompt=f"Side-by-side 3D macro studio comparison of a cheap counterfeit vs certified high-quality version of '{clean_topic}', subtle red accent left and emerald accent right. {studio_suffix}",
        ),
        StoryScene(
            scene_no=4,
            scene_type="stat_grid",
            header_title="DATA PENGUJIAN",
            header_subtitle="RISIKO PRODUK TANPA SERTIFIKASI",
            narration="Mayoritas produk murah tanpa sertifikasi gagal di uji ketahanan dan keamanan. Sedikit lebih hemat di awal, tapi risikonya jauh lebih mahal!",
            highlight_word="sertifikasi",
            stat_value="99% GAGAL",
            stat_label="Produk tanpa sertifikasi resmi rawan bermasalah",
            visual_motif="grid_400",
            visual_prompt="",
        ),
        StoryScene(
            scene_no=5,
            scene_type="chip_shield",
            header_title="FITUR PROTEKSI WAJIB",
            header_subtitle="CEK SEBELUM BELI",
            narration="Pastikan kamu selalu memilih produk dengan sertifikasi keamanan resmi, proteksi otomatis, dan garansi jelas.",
            highlight_word="resmi",
            bullet_points=p_points[:3],
            visual_motif="chip_shield",
            visual_prompt=f"Futuristic 3D translucent crystal safety shield and precision protective core representing certified quality for '{clean_topic}', emerald and cyan studio rim glow. {studio_suffix}",
        ),
    ]
    if use_aff:
        price_str = f" di kisaran {p_price}" if p_price else ""
        scenes.append(
            StoryScene(
                scene_no=6,
                scene_type="product_showcase",
                header_title="REKOMENDASI AMAN",
                header_subtitle=f"{(product or {}).get('badge_text') or 'CERTIFIED'}",
                narration=f"Salah satu pilihan aman yang bisa kamu pertimbangkan adalah {p_name}{price_str}. Proteksinya lengkap buat pemakaian harian.",
                highlight_word=p_name.split()[0],
                stat_value=p_price or "Cek Keranjang",
                stat_label=p_name,
                bullet_points=p_points[:3],
                visual_motif="product_card",
                visual_prompt=f"Luxury dark-studio 3D product photography of '{p_name}' resting on a sleek dark matte circular pedestal with soft cyan-white rim lighting. {studio_suffix}",
            )
        )
    scenes.append(
        StoryScene(
            scene_no=len(scenes) + 1,
            scene_type="cta",
            header_title="SIMPAN & BAGIKAN",
            header_subtitle=handle,
            narration="Dari luar memang sering kelihatan sama, tapi detail kecil di dalamnya yang menyelamatkan kamu. Follow dan kirim ke orang terdekatmu!",
            highlight_word="Follow",
            stat_value="FOLLOW & SHARE",
            stat_label="Biar makin banyak yang paham faktanya!",
            visual_motif="share_cta",
            visual_prompt=f"Minimalist luxury dark-studio 3D hero composition of '{clean_topic}' with refined cool cyan studio rim lighting. {studio_suffix}",
        )
    )

    default_tags = [t.strip() for t in (brand.get("default_hashtags") or "#edukasi #fakta #fyp").split() if t.strip()]
    caption = (
        f"{clean_topic} — jangan cuma lihat dari luarnya! ⚡\n"
        + (f"Rekomendasi aman: {p_name} ({p_price}) — cek Keranjang Kuning / link profil! 🛒\n" if use_aff else "")
        + "Simpan & kirim ke temanmu biar gak salah pilih! 👇"
    )
    return StoryboardPlan(
        title=clean_topic[:68],
        hook_summary=scenes[0].narration,
        caption=caption,
        hashtags=default_tags[:7],
        scenes=scenes,
    )


def generate_explainer_storyboard(
    topic: str,
    brand: Dict[str, Any],
    product: Optional[Dict[str, Any]] = None,
    reference_notes: str = "",
    scene_count: int = 7,
    gemini_api_key: str = "",
    gemini_model: str = "gemini-4-hydrogen",
) -> StoryboardPlan:
    """
    Generate a crisp @hasyaapp-style 6-8 scene explainer storyboard.
    Uses Gemini 4 Hydrogen (Interactions API Structured Output) if API key is present,
    otherwise uses the built-in local Dark-Studio Script Engine.
    """
    if not gemini_api_key or not gemini_api_key.strip():
        return _build_local_explainer_storyboard(topic, brand, product, reference_notes)

    use_aff = bool(product) and int(brand.get("affiliate_enabled", 1)) == 1
    product_block = "Tidak ada produk affiliate (100% edukasi/dokumenter murni)."
    if use_aff and product:
        product_block = (
            f"Nama Produk: {product.get('name')}\n"
            f"Harga: {product.get('price_text')}\n"
            f"Keunggulan: {product.get('key_points_json')}\n"
            f"ATURAN SOFT AFFILIATE: Sisipkan produk ini secara HALUS di adegan ke-{scene_count - 1} "
            f"(visual_motif='product_card') sebagai contoh solusi aman, BUKAN hard-selling norak!"
        )

    prompt = f"""Kamu adalah Scriptwriter & Motion-Graphics Director bergaya @hasyaapp (edukasi fakta/teknologi visual dark-studio yang elegan, tajam, berbasis data/angka, dengan jembatan Soft Affiliate yang super halus).

Buat Storyboard {scene_count} adegan untuk video Reels/TikTok 9:16 (total ~45-65 detik):
- Akun Brand: {brand.get('name')} ({brand.get('handle')}, niche: {brand.get('niche')})
- Topik/Kasus: {topic}
- Catatan Tambahan: {reference_notes or '-'}
- Produk Affiliate:
{product_block}

ATURAN WAJIB GAYA @hasyaapp:
1. Adegan 1 (hook, visual_motif='circuit_danger'): Langsung buka dengan fakta/angka mengejutkan dalam 1 kalimat tajam (12-18 kata).
2. Adegan 2..{scene_count - 2}: Jelaskan mekanisme/bukti data dengan variasi `visual_motif` dari: `voltage_flow`, `gap_compare`, `grid_400`, `charging_curve`, `chip_shield`. Isi `stat_value`, `stat_label`, dan `highlight_word` (1-2 kata kunci dari narasi untuk dibingkai kotak biru Figma!).
3. Adegan {scene_count - 1}: {"Gunakan visual_motif='product_card' untuk Soft Affiliate produk di atas + sebutkan harga & fitur proteksinya secara natural." if use_aff else "Rangkum poin proteksi/pelajaran terpenting menggunakan visual_motif='chip_shield'."}
4. Adegan {scene_count} (cta, visual_motif='share_cta'): Kalimat penutup reflektif yang menyambung ke hook awal + ajakan Follow & kirim ke teman.
5. Gunakan Bahasa Indonesia percakapan modern yang cerdas, lugas, dan enak didengar saat dibacakan narator TTS.
6. WAJIB isi `visual_prompt` (Bahasa Inggris, khusus untuk Gemini Nano Banana 2.1 3D Studio Image Gen) di setiap adegan KECUALI `grid_400` (biarkan kosong): deskripsikan objek 3D realistis bergaya Blender/Octane Apple Keynote yang sesuai persis dengan topik adegan, di tengah-tengah frame 9:16 pada latar matte dark charcoal `#090c12` dengan ruang gelap luas di atas dan bawah untuk teks, TANPA teks/angka/logo/watermark apapun!
"""
    try:
        client = genai.Client(api_key=gemini_api_key.strip())
        interaction = client.interactions.create(
            model=gemini_model or "gemini-4-hydrogen",
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": StoryboardPlan.model_json_schema(),
            },
        )
        plan = StoryboardPlan.model_validate_json(interaction.output_text)
        if plan.scenes:
            return plan
    except Exception as exc:
        print(f"[Explainer Script Engine] Fallback ke local storyboard: {exc}")

    return _build_local_explainer_storyboard(topic, brand, product, reference_notes)
