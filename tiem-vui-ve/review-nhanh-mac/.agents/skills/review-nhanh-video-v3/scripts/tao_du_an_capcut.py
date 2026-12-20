"""Tao du an nhap CapCut Desktop (v9.9+) tu dong cho kenh Review Nhanh:
  - Track 0 (Video chinh): video 1080x1920 da cat ghep + phu khung xanh + ve the chu.
  - Track 1 (Nhac nen): tiktok.mp4 dat ngoai khung hinh (transform.x = 2.31), cat khop do dai video, ha san volume = 0.18.
  - Track 2 (Van ban cho 'Giong be'): loi doc da chuan hoa (tranh doc sai 'sa-xi', 'dau nhan'),
    tu chia thanh 1-2 doan <=420 ky tu de khong vuot gioi han ky tu TTS cua CapCut, dat ngoai khung hinh (transform.x = 2.5).

Sau khi chay script nay:
  Chu kenh chi can mo CapCut Desktop -> bam du an dau tien -> chon thanh chu -> Chuyen van ban thanh giong noi -> chon 'Giong be' (tang am luong ~210% / +6dB, chinh toc do video nhe neu can khop do dai giong) -> Xuat video ve may!

Dung:
  python tao_du_an_capcut.py <video_1080x1920.mp4> <loi_doc.txt> --name "RN-Ten-San-Pham" [--bgm <tiktok.mp4>] [--out-root <capcut_drafts_dir>]
"""
import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

DEFAULT_CAPCUT_ROOT = r"C:\Users\Envy\AppData\Local\CapCut\User Data\Projects\com.lveditor.draft"
DEFAULT_MUSIC_VIDEO = r"C:\Users\Envy\Music\tiktok.mp4"


def new_uid() -> str:
    return str(uuid.uuid4()).upper()


def probe_media(path: str):
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", path],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(p.stdout)
    dur_us = int(round(float(info["format"]["duration"]) * 1_000_000))
    w, h, has_audio = 1080, 1920, False
    for s in info.get("streams", []):
        if s.get("codec_type") == "video":
            w, h = int(s["width"]), int(s["height"])
        elif s.get("codec_type") == "audio":
            has_audio = True
    return dur_us, w, h, has_audio


def normalize_for_capcut_giong_be(text: str) -> str:
    """Chuan hoa nhe de 'Giong be' trong CapCut khong doc sai don vi va tu tieng Anh."""
    t = text.strip()
    t = re.sub(r"(\d+)\s*[xX×]\s*(\d+)", r"\1 nhân \2", t)
    for pat, rep in [
        (r"(\d+)\s*cm\b", r"\1 xen-ti-mét"),
        (r"(\d+)\s*mm\b", r"\1 mi-li-mét"),
        (r"(\d+)\s*ml\b", r"\1 mi-li"),
        (r"(\d+)\s*kg\b", r"\1 ký"),
        (r"(\d+)\s*-\s*(\d+)\s*k\b", r"\1 đến \2 nghìn"),
        (r"\bsize\b", "sai"),
        (r"\bset\b", "sét"),
        (r"\bcombo\b", "com-bô"),
    ]:
        t = re.sub(pat, rep, t, flags=re.IGNORECASE)
    t = re.sub(r"[\U00010000-\U0010ffff]", "", t)
    return re.sub(r"\s+", " ", t).strip()


def split_script_chunks(text: str, max_chars: int = 420):
    """Chia kich ban theo cau sao cho moi doan <= max_chars ky tu (tranh gioi han TTS 500 ky tu cua CapCut)."""
    if len(text) <= max_chars:
        return [text]
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    chunks, cur = [], ""
    for s in sentences:
        cand = f"{cur} {s}".strip() if cur else s
        if len(cand) <= max_chars or not cur:
            cur = cand
        else:
            chunks.append(cur)
            cur = s
    if cur:
        chunks.append(cur)
    return chunks


def make_video_material(path_str: str, dur_us: int, w: int, h: int, has_audio: bool):
    vid_id = new_uid()
    p_norm = path_str.replace("\\", "/")
    return {
        "id": vid_id,
        "unique_id": hashlib.md5(p_norm.encode("utf-8")).hexdigest(),
        "type": "video",
        "duration": dur_us,
        "path": p_norm,
        "media_path": "",
        "local_id": "",
        "has_audio": has_audio,
        "reverse_path": "",
        "intensifies_path": "",
        "reverse_intensifies_path": "",
        "intensifies_audio_path": "",
        "cartoon_path": "",
        "width": w,
        "height": h,
        "category_id": "",
        "category_name": "local",
        "material_id": "",
        "material_name": os.path.basename(p_norm),
        "material_url": "",
        "crop": {
            "upper_left_x": 0.0, "upper_left_y": 0.0,
            "upper_right_x": 1.0, "upper_right_y": 0.0,
            "lower_left_x": 0.0, "lower_left_y": 1.0,
            "lower_right_x": 1.0, "lower_right_y": 1.0,
        },
        "crop_ratio": "free",
        "audio_fade": None,
        "crop_scale": 1.0,
        "extra_type_option": 0,
        "stable": {"stable_level": 0, "matrix_path": "", "time_range": {"start": 0, "duration": 0}},
        "matting": {
            "flag": 0, "path": "", "interactiveTime": [], "has_use_quick_brush": False,
            "strokes": [], "has_use_quick_eraser": False, "expansion": 0, "feather": 0,
            "reverse": False, "custom_matting_id": "", "enable_matting_stroke": False,
            "is_clould": False, "mask_video_path": "", "cloud_product_fps": 0.0, "usage": "",
        },
        "source": 0,
        "source_platform": 0,
        "formula_id": "",
        "check_flag": 62978047,
        "video_algorithm": {
            "algorithms": [], "time_range": None, "path": "", "gameplay_configs": [],
            "ai_in_painting_config": [], "complement_frame_config": None, "motion_blur_config": None,
            "deflicker": None, "noise_reduction": None, "quality_enhance": None, "super_resolution": None,
            "ai_background_configs": [], "smart_complement_frame": None, "aigc_generate": None,
            "aigc_generate_list": [], "mouth_shape_driver": None, "ai_expression_driven": None,
            "ai_motion_driven": None, "image_interpretation": None,
            "story_video_modify_video_config": {
                "task_id": "", "is_overwrite_last_video": False, "tracker_task_id": "",
                "generate_id": "", "generate_card_id": "",
            },
            "skip_algorithm_index": [],
        },
        "is_unified_beauty_mode": False,
        "is_set_beauty_mode": False,
        "object_locked": None,
        "smart_motion": None,
        "multi_camera_info": None,
        "freeze": None,
        "picture_from": "none",
        "picture_set_category_id": "",
        "picture_set_category_name": "",
        "team_id": "",
        "local_material_id": str(uuid.uuid4()),
        "origin_material_id": "",
        "request_id": "",
        "has_sound_separated": False,
        "is_text_edit_overdub": False,
        "is_ai_generate_content": False,
        "is_video_copilot_aigc_content": False,
        "aigc_type": "none",
        "is_copyright": False,
        "aigc_history_id": "",
        "aigc_item_id": "",
        "local_material_from": "",
        "smart_match_info": None,
        "beauty_face_preset_infos": [],
        "beauty_body_preset_id": "",
        "beauty_face_auto_preset": {"preset_id": "", "name": "", "rate_map": "", "scene": ""},
        "beauty_face_auto_preset_infos": [],
        "beauty_body_auto_preset": None,
        "live_photo_timestamp": -1,
        "live_photo_cover_path": "",
        "content_feature_info": None,
        "corner_pin": None,
        "surface_trackings": [],
        "video_mask_stroke": {
            "resource_id": "", "path": "", "type": "", "color": "", "size": 0.0,
            "alpha": 0.0, "distance": 0.0, "texture": 0.0, "horizontal_shift": 0.0, "vertical_shift": 0.0,
        },
        "video_mask_shadow": {
            "resource_id": "", "path": "", "color": "", "alpha": 0.0, "blur": 0.0, "distance": 0.0, "angle": 0.0,
        },
        "pre_applied_vip_materials": [],
        "workflow_node_id": "",
    }


def attach_video_extras(materials: dict, speed_val: float = 1.0):
    sp_id, ph_id, cv_id, scm_id, mc_id, vs_id = [new_uid() for _ in range(6)]
    materials["speeds"].append({"id": sp_id, "type": "speed", "mode": 0, "speed": speed_val, "curve_speed": None})
    materials["placeholder_infos"].append({
        "id": ph_id, "type": "placeholder_info", "meta_type": "none",
        "res_path": "", "res_text": "", "error_path": "", "error_text": "",
    })
    materials["canvases"].append({
        "id": cv_id, "type": "canvas_color", "color": "", "blur": 0.0, "image": "",
        "album_image": "", "image_id": "", "image_name": "", "source_platform": 0, "team_id": "",
    })
    materials["sound_channel_mappings"].append({
        "id": scm_id, "type": "", "audio_channel_mapping": 0, "is_config_open": False,
    })
    materials["material_colors"].append({
        "id": mc_id, "is_color_clip": False, "is_gradient": False, "solid_color": "",
        "gradient_colors": [], "gradient_percents": [], "gradient_angle": 90.0, "width": 0.0, "height": 0.0,
    })
    materials["vocal_separations"].append({
        "id": vs_id, "type": "vocal_separation", "choice": 0, "removed_sounds": [],
        "time_range": None, "production_path": "", "final_algorithm": "", "enter_from": "",
    })
    return [sp_id, ph_id, cv_id, scm_id, mc_id, vs_id]


def make_video_segment(mat_id: str, src_start: int, dur_us: int, volume: float, tx: float, render_idx: int, track_idx: int, extra_refs: list):
    return {
        "id": new_uid(),
        "source_timerange": {"start": src_start, "duration": dur_us},
        "target_timerange": {"start": 0, "duration": dur_us},
        "render_timerange": {"start": 0, "duration": 0},
        "desc": "",
        "state": 0,
        "speed": 1.0,
        "is_loop": False,
        "is_tone_modify": False,
        "reverse": False,
        "intensifies_audio": False,
        "cartoon": False,
        "volume": volume,
        "last_nonzero_volume": volume if volume > 0 else 1.0,
        "clip": {
            "scale": {"x": 1.0, "y": 1.0},
            "rotation": 0.0,
            "rotation3d": [],
            "transform": {"x": tx, "y": 0.0},
            "flip": {"vertical": False, "horizontal": False},
            "alpha": 1.0,
        },
        "uniform_scale": {"on": True, "value": 1.0},
        "material_id": mat_id,
        "extra_material_refs": extra_refs,
        "render_index": render_idx,
        "keyframe_refs": [],
        "enable_lut": True,
        "enable_adjust": True,
        "enable_hsl": False,
        "visible": True,
        "group_id": "",
        "enable_color_curves": True,
        "enable_hsl_curves": True,
        "track_render_index": track_idx,
        "hdr_settings": {"mode": 1, "intensity": 1.0, "nits": 1000},
        "hdr_vivid_settings": None,
        "enable_color_wheels": True,
        "track_attribute": 0,
        "is_placeholder": False,
        "template_id": "",
        "enable_smart_color_adjust": False,
        "template_scene": "default",
        "common_keyframes": [],
        "caption_info": None,
        "responsive_layout": {"enable": False, "target_follow": "", "size_layout": 0, "horizontal_pos_layout": 0, "vertical_pos_layout": 0},
        "enable_color_match_adjust": False,
        "enable_color_correct_adjust": False,
        "enable_adjust_mask": False,
        "raw_segment_id": "",
        "lyric_keyframes": None,
        "enable_video_mask": True,
        "digital_human_template_group_id": "",
        "color_correct_alg_result": "",
        "source": "segmentsourcenormal",
        "enable_mask_stroke": False,
        "enable_mask_shadow": False,
        "enable_color_adjust_pro": False,
        "segment_color_tag": "",
        "lumi_occlusion": None,
    }


def make_text_material_and_segment(materials: dict, chunk_text: str, start_us: int, dur_us: int, render_idx: int):
    t_id = new_uid()
    anim_id = new_uid()
    materials["material_animations"].append({
        "id": anim_id, "type": "sticker_animation", "animations": [], "multi_language_current": "none",
    })
    content_obj = {
        "text": chunk_text,
        "styles": [{
            "fill": {"content": {"render_type": "solid", "solid": {"color": [1.0, 1.0, 1.0]}}},
            "size": 12,
            "useLetterColor": True,
            "range": [0, len(chunk_text)],
        }],
    }
    mat = {
        "recognize_task_id": "", "id": t_id, "name": "", "recognize_text": "", "recognize_model": "",
        "punc_model": "", "type": "text", "content": json.dumps(content_obj, ensure_ascii=False),
        "base_content": "", "words": {"start_time": [], "end_time": [], "text": []},
        "current_words": {"start_time": [], "end_time": [], "text": []}, "global_alpha": 1.0,
        "combo_info": {"text_templates": []},
        "caption_template_info": {
            "resource_id": "", "third_resource_id": "", "resource_name": "", "category_id": "",
            "category_name": "", "effect_id": "", "request_id": "", "path": "", "is_new": False, "source_platform": 0,
        },
        "layer_weight": 1, "letter_spacing": 0.0, "text_curve": None, "text_loop_on_path": False,
        "offset_on_path": 0.0, "enable_path_typesetting": False, "text_exceeds_path_process_type": 0,
        "text_typesetting_paths": None, "text_typesetting_paths_file": "", "text_typesetting_path_index": 0,
        "line_spacing": 0.02, "has_shadow": False, "shadow_color": "", "shadow_alpha": 0.9,
        "shadow_smoothing": 0.45, "shadow_distance": 5.0, "shadow_point": {"x": 0.636, "y": -0.636},
        "shadow_angle": -45.0, "shadow_thickness_projection_enable": False,
        "shadow_thickness_projection_angle": 0.0, "shadow_thickness_projection_distance": 0.0,
        "border_alpha": 1.0, "border_color": "", "border_width": 0.08, "border_mode": 0,
        "style_name": "", "text_color": "#ffffff", "text_alpha": 1.0, "font_name": "",
        "font_title": "none", "font_size": 12.0, "font_path": "", "font_id": "", "font_resource_id": "",
        "initial_scale": 1.0, "font_url": "", "typesetting": 0, "alignment": 1, "line_feed": 1,
        "use_effect_default_color": False, "is_rich_text": False, "shape_clip_x": False, "shape_clip_y": False,
        "ktv_color": "", "text_to_audio_ids": [], "bold_width": 0.0, "italic_degree": 0,
        "underline": False, "underline_width": 0.05, "underline_offset": 0.22, "sub_type": 0,
        "check_flag": 7, "text_size": 30, "font_category_name": "", "font_source_platform": 0,
        "font_third_resource_id": "", "font_category_id": "", "add_type": 0, "operation_type": 0,
        "recognize_type": 0, "fonts": [], "background_color": "", "background_alpha": 1.0,
        "background_style": 0, "background_round_radius": 0.0, "background_width": 0.14,
        "background_height": 0.14, "background_vertical_offset": 0.0, "background_horizontal_offset": 0.0,
        "background_fill": "", "single_char_bg_enable": False, "single_char_bg_color": "",
        "single_char_bg_alpha": 1.0, "single_char_bg_round_radius": 0.3, "single_char_bg_width": 0.0,
        "single_char_bg_height": 0.0, "single_char_bg_vertical_offset": 0.0, "single_char_bg_horizontal_offset": 0.0,
        "font_team_id": "", "tts_auto_update": False, "text_preset_resource_id": "", "group_id": "",
        "preset_id": "", "preset_name": "", "preset_category": "", "preset_category_id": "",
        "preset_index": 0, "preset_has_set_alignment": False, "force_apply_line_max_width": False,
        "language": "vi", "relevance_segment": [], "original_size": [], "fixed_width": -1.0,
        "fixed_height": -1.0, "autoAdaptCanvasEnabled": False, "line_max_width": 0.82,
        "oneline_cutoff": False, "cutoff_postfix": "", "subtitle_template_original_fontsize": 0.0,
        "subtitle_keywords": None, "inner_padding": -1.0, "multi_language_current": "none",
        "source_from": "", "is_lyric_effect": False, "lyric_group_id": "",
        "lyrics_template": {
            "resource_id": "", "resource_name": "", "panel": "", "effect_id": "",
            "path": "", "category_id": "", "category_name": "", "request_id": "",
        },
        "is_batch_replace": False, "is_words_linear": False, "ssml_content": "",
        "subtitle_keywords_config": None, "sub_template_id": -1, "translate_original_text": "", "adjust_params": [],
    }
    materials["texts"].append(mat)

    seg = {
        "id": new_uid(),
        "source_timerange": None,
        "target_timerange": {"start": start_us, "duration": dur_us},
        "render_timerange": {"start": 0, "duration": 0},
        "desc": "", "state": 0, "speed": 1.0, "is_loop": False, "is_tone_modify": False,
        "reverse": False, "intensifies_audio": False, "cartoon": False,
        "volume": 1.0, "last_nonzero_volume": 1.0,
        # Dat ngoai khung hinh (x = 2.5) de khong bao gio che video!
        "clip": {
            "scale": {"x": 0.5, "y": 0.5}, "rotation": 0.0, "rotation3d": [],
            "transform": {"x": 2.5, "y": 0.0},
            "flip": {"vertical": False, "horizontal": False}, "alpha": 1.0,
        },
        "uniform_scale": {"on": True, "value": 1.0},
        "material_id": t_id,
        "extra_material_refs": [anim_id],
        "render_index": render_idx,
        "keyframe_refs": [], "enable_lut": False, "enable_adjust": False, "enable_hsl": False,
        "visible": True, "group_id": "", "enable_color_curves": True, "enable_hsl_curves": True,
        "track_render_index": 2, "hdr_settings": None, "hdr_vivid_settings": None,
        "enable_color_wheels": True, "track_attribute": 0, "is_placeholder": False,
        "template_id": "", "enable_smart_color_adjust": False, "template_scene": "default",
        "common_keyframes": [], "caption_info": None,
        "responsive_layout": {"enable": False, "target_follow": "", "size_layout": 0, "horizontal_pos_layout": 0, "vertical_pos_layout": 0},
        "enable_color_match_adjust": False, "enable_color_correct_adjust": False, "enable_adjust_mask": False,
        "raw_segment_id": "", "lyric_keyframes": None, "enable_video_mask": True,
        "digital_human_template_group_id": "", "color_correct_alg_result": "",
        "source": "segmentsourcenormal", "enable_mask_stroke": False, "enable_mask_shadow": False,
        "enable_color_adjust_pro": False, "segment_color_tag": "", "lumi_occlusion": None,
    }
    return seg


def is_capcut_running() -> bool:
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq CapCut.exe"], capture_output=True, text=True).stdout
        return "CapCut.exe" in out
    except Exception:
        return False


def main() -> None:
    ap = argparse.ArgumentParser(description="Tao du an CapCut Desktop gan san video + nhac tiktok.mp4 + kich ban Giong be")
    ap.add_argument("video_mp4", help="Duong dan video 1080x1920 da dung")
    ap.add_argument("loi_txt", help="Tep van ban chua loi doc")
    ap.add_argument("--name", required=True, help="Ten du an hien thi trong CapCut (vd: RN-Ao-Len)")
    ap.add_argument("--bgm", help="Duong dan tep tiktok.mp4 nhac nen")
    ap.add_argument("--bgm-start", type=float, default=0.0, help="Moc giay bat dau lay nhac trong tiktok.mp4")
    ap.add_argument("--bgm-vol", type=float, default=0.18, help="Am luong nhac nen (mac dinh 0.18 khop du an 1205)")
    ap.add_argument("--out-root", default=DEFAULT_CAPCUT_ROOT, help="Thu muc com.lveditor.draft cua CapCut")
    args = ap.parse_args()

    skill_dir = Path(__file__).resolve().parent.parent
    base_tpl_path = skill_dir / "assets" / "capcut_base_990.json"
    tpl = json.loads(base_tpl_path.read_text(encoding="utf-8"))
    dc = copy.deepcopy(tpl["draft_content"])
    dm = copy.deepcopy(tpl["draft_meta_info"])

    video_abs = str(Path(args.video_mp4).resolve())
    vid_dur_us, vw, vh, v_has_audio = probe_media(video_abs)

    # Tim nhac nen tiktok.mp4
    bgm_candidates = [
        args.bgm,
        str(skill_dir / "assets" / "bgm" / "tiktok.mp4"),
        DEFAULT_MUSIC_VIDEO,
    ]
    bgm_abs = next((str(Path(c).resolve()) for c in bgm_candidates if c and os.path.exists(c)), None)

    raw_script = Path(args.loi_txt).read_text(encoding="utf-8-sig")
    clean_script = normalize_for_capcut_giong_be(raw_script)
    chunks = split_script_chunks(clean_script, max_chars=420)

    mats = dc["materials"]
    tracks = []

    # Track 0: Main 1080x1920 video
    v_mat = make_video_material(video_abs, vid_dur_us, vw, vh, v_has_audio)
    mats["videos"].append(v_mat)
    v_refs = attach_video_extras(mats, speed_val=1.0)
    v_seg = make_video_segment(v_mat["id"], 0, vid_dur_us, 1.0, 0.0, 0, 0, v_refs)
    tracks.append({"id": new_uid(), "type": "video", "segments": [v_seg], "flag": 0, "attribute": 0, "name": "", "is_default_name": True})

    # Track 1: Offscreen tiktok.mp4 BGM (volume = 0.18, transform.x = 2.3137 khop 1205)
    if bgm_abs:
        b_dur_us, bw, bh, b_has_audio = probe_media(bgm_abs)
        b_start_us = min(int(args.bgm_start * 1_000_000), max(0, b_dur_us - vid_dur_us))
        b_mat = make_video_material(bgm_abs, b_dur_us, bw, bh, b_has_audio)
        mats["videos"].append(b_mat)
        b_refs = attach_video_extras(mats, speed_val=1.0)
        b_seg = make_video_segment(b_mat["id"], b_start_us, vid_dur_us, args.bgm_vol, 2.3137, 1, 1, b_refs)
        tracks.append({"id": new_uid(), "type": "video", "segments": [b_seg], "flag": 2, "attribute": 0, "name": "", "is_default_name": True})

    # Track 2: Offscreen Text chunk(s) ready for 1-click "Giong be" TTS
    total_chars = max(1, sum(len(c) for c in chunks))
    cur_start = 0
    text_segs = []
    for idx, ch in enumerate(chunks):
        seg_dur = (vid_dur_us - cur_start) if idx == len(chunks) - 1 else int(round(vid_dur_us * len(ch) / total_chars))
        t_seg = make_text_material_and_segment(mats, ch, cur_start, seg_dur, 14000 + idx)
        text_segs.append(t_seg)
        cur_start += seg_dur
    tracks.append({"id": new_uid(), "type": "text", "segments": text_segs, "flag": 0, "attribute": 0, "name": "", "is_default_name": True})

    out_root = Path(args.out_root)
    draft_dir = out_root / args.name
    # Giu nguyen draft_id neu thu muc du an da ton tai (giup mo duoc ngay ca khi CapCut dang bat!)
    existing_meta = draft_dir / "draft_meta_info.json"
    draft_id = new_uid()
    if existing_meta.exists():
        try:
            old_dm = json.loads(existing_meta.read_text(encoding="utf-8"))
            if old_dm.get("draft_id"):
                draft_id = old_dm["draft_id"]
        except Exception:
            pass

    timeline_id = new_uid()
    proj_id = new_uid()
    now_sec = int(time.time())
    now_us = int(time.time() * 1_000_000)

    # Trong CapCut 9.9 Multi-Timeline, dc["id"] trung voi main_timeline_id!
    dc["id"] = timeline_id
    dc["duration"] = vid_dur_us
    dc["fps"] = 30.0
    dc["canvas_config"] = {"ratio": "original", "width": 1080, "height": 1920, "background": None}
    dc["tracks"] = tracks
    dc["create_time"] = now_sec
    dc["update_time"] = now_sec
    dc_json = json.dumps(dc, ensure_ascii=False, indent=2)

    draft_dir.mkdir(parents=True, exist_ok=True)
    for sub in ("Resources", "textReading", "Timelines", "subdraft", "common_attachment"):
        (draft_dir / sub).mkdir(exist_ok=True)

    # Xoa draft.extra cu neu co de CapCut khong bao loi lech chu ky
    for stale in (draft_dir / "draft.extra",):
        if stale.exists():
            stale.unlink()

    # Tao anh bia draft_cover.jpg tu video
    cover_jpg = draft_dir / "draft_cover.jpg"
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", "0.5", "-i", video_abs, "-frames:v", "1", "-vf", "scale=360:-2", str(cover_jpg)],
        check=False,
    )

    fold_str = str(draft_dir).replace("\\", "/")
    dm["draft_id"] = draft_id
    dm["draft_name"] = args.name
    dm["draft_fold_path"] = fold_str
    dm["draft_root_path"] = str(out_root)
    dm["draft_cover"] = "draft_cover.jpg"
    dm["tm_draft_create"] = now_us
    dm["tm_draft_modified"] = now_us
    dm["tm_duration"] = vid_dur_us

    # 1. Ghi cac tep JSON goc cua du an
    (draft_dir / "draft_content.json").write_text(dc_json, encoding="utf-8")
    (draft_dir / "draft_content.json.bak").write_text(dc_json, encoding="utf-8")
    (draft_dir / "template-2.tmp").write_text(dc_json, encoding="utf-8")
    (draft_dir / "draft_meta_info.json").write_text(json.dumps(dm, ensure_ascii=False, indent=2), encoding="utf-8")
    (draft_dir / "draft_biz_config.json").write_text("", encoding="utf-8")
    (draft_dir / "key_value.json").write_text("{}", encoding="utf-8")
    (draft_dir / "draft_agency_config.json").write_text(
        json.dumps({"is_auto_agency_enabled": False, "is_auto_agency_popup": False, "is_single_agency_mode": False, "marterials": []}),
        encoding="utf-8",
    )
    (draft_dir / "draft_virtual_store.json").write_text(
        json.dumps({"draft_materials": [], "draft_virtual_store": [{"type": 0, "value": [{"creation_time": 0, "display_name": "", "filter_type": 0, "id": "", "import_time": 0, "import_time_us": 0, "material_color_tag": "", "sort_sub_type": 0, "sort_type": 0, "subdraft_filter_type": 0}]}]}),
        encoding="utf-8",
    )
    (draft_dir / "performance_opt_info.json").write_text(
        json.dumps({"manual_cancle_precombine_segs": None, "need_auto_precombine_segs": None}),
        encoding="utf-8",
    )
    (draft_dir / "timeline_layout.json").write_text(
        json.dumps({"dockItems": [{"dockIndex": 0, "ratio": 1, "timelineIds": [timeline_id], "timelineNames": ["Dòng thời gian 01"]}], "layoutOrientation": 1}, ensure_ascii=False),
        encoding="utf-8",
    )
    (draft_dir / "draft_settings").write_text(
        f"[General]\r\ndraft_create_time={now_sec}\r\ndraft_last_edit_time={now_sec}\r\nreal_edit_seconds=10\r\nreal_edit_keys=1\r\ncloud_last_modify_platform=windows\r\n",
        encoding="utf-8",
    )

    pc_common = {
        "ai_packaging_infos": [],
        "ai_packaging_report_info": {"caption_id_list": [], "commercial_material": "", "material_source": "", "method": "", "page_from": "", "style": "", "task_id": "", "text_style": "", "tos_id": "", "video_category": ""},
        "broll": {"ai_packaging_infos": [], "ai_packaging_report_info": {"caption_id_list": [], "commercial_material": "", "material_source": "", "method": "", "page_from": "", "style": "", "task_id": "", "text_style": "", "tos_id": "", "video_category": ""}},
        "commercial_music_category_ids": [], "pc_feature_flag": 0, "recognize_tasks": [],
        "reference_lines_config": {"horizontal_lines": [], "is_lock": False, "is_visible": False, "vertical_lines": []},
        "safe_area_type": 0, "template_item_infos": [], "unlock_template_ids": [],
    }
    pc_common_json = json.dumps(pc_common, ensure_ascii=False)
    (draft_dir / "attachment_pc_common.json").write_text(pc_common_json, encoding="utf-8")

    common_files = {
        "attachment_action_scene.json": '{"action_scene":{"removed_segments":[],"segment_infos":[]}}',
        "attachment_pc_timeline.json": '{"reference_lines_config":{"horizontal_lines":[],"is_lock":false,"is_visible":false,"vertical_lines":[]},"safe_area_type":0}',
        "attachment_plugin_draft.json": '{"plugin_draft":{"plugin_segments":[],"version":"1.0.0"}}',
        "attachment_script_video.json": '{"script_video":{"attachment_valid":false,"language":"","overdub_recover":[],"overdub_sentence_ids":[],"parts":[],"sync_subtitle":false,"translate_segments":[],"translate_type":"","version":"1.0.0"}}',
        "attachment_id_mapping.json": '{"id_mapping":{"mapping":[],"next_index":1001,"version":"1.0.0"}}',
    }
    for fn, content in common_files.items():
        (draft_dir / "common_attachment" / fn).write_text(content, encoding="utf-8")

    # 2. Ghi cau truc Multi-Timeline bat buoc cua CapCut 9.9 (Timelines/project.json + Timelines/<timeline_id>/)
    tl_proj = {
        "config": {"color_space": -1, "hdr_vivid": False, "mixed_track_mode_on": False, "render_index_track_mode_on": False, "use_float_render": False},
        "create_time": now_us,
        "id": proj_id,
        "main_timeline_id": timeline_id,
        "timelines": [{"create_time": now_us, "id": timeline_id, "is_marked_delete": False, "name": "Dòng thời gian 01", "update_time": now_us}],
        "update_time": now_us,
        "version": 0,
    }
    tl_proj_json = json.dumps(tl_proj, ensure_ascii=False)
    (draft_dir / "Timelines" / "project.json").write_text(tl_proj_json, encoding="utf-8")
    (draft_dir / "Timelines" / "project.json.bak").write_text(tl_proj_json, encoding="utf-8")

    tl_sub = draft_dir / "Timelines" / timeline_id
    (tl_sub / "attachment" / "patch").mkdir(parents=True, exist_ok=True)
    (tl_sub / "common_attachment").mkdir(parents=True, exist_ok=True)
    (tl_sub / "draft_content.json").write_text(dc_json, encoding="utf-8")
    (tl_sub / "draft_content.json.bak").write_text(dc_json, encoding="utf-8")
    (tl_sub / "template-2.tmp").write_text(dc_json, encoding="utf-8")
    (tl_sub / "attachment_pc_common.json").write_text(pc_common_json, encoding="utf-8")
    (tl_sub / "attachment" / "patch" / "patch.json").write_text('{"patch_data":[]}', encoding="utf-8")
    (tl_sub / "attachment" / "patch" / "mini_draft.json").write_text(dc_json, encoding="utf-8")
    if cover_jpg.exists():
        shutil.copy2(cover_jpg, tl_sub / "draft_cover.jpg")
    for fn, content in common_files.items():
        (tl_sub / "common_attachment" / fn).write_text(content, encoding="utf-8")

    # Dang ky vao root_meta_info.json neu nam trong thu muc CapCut
    root_meta_path = out_root / "root_meta_info.json"
    if root_meta_path.exists():
        if is_capcut_running():
            print("LUU Y: CapCut.exe dang mo! Hay dong va mo lai CapCut de thay du an moi tren man hinh chinh.")
        shutil.copy2(root_meta_path, out_root / "root_meta_info.json.bak")
        rm = json.loads(root_meta_path.read_text(encoding="utf-8"))
        store = [x for x in rm.get("all_draft_store", []) if x.get("draft_name") != args.name]
        mat_size = os.path.getsize(video_abs) + (os.path.getsize(bgm_abs) if bgm_abs else 0)
        entry = {
            "cloud_draft_cover": False,
            "cloud_draft_sync": False,
            "draft_cloud_last_action_download": False,
            "draft_cloud_purchase_info": "",
            "draft_cloud_template_id": "",
            "draft_cloud_tutorial_info": "",
            "draft_cloud_videocut_purchase_info": "",
            "draft_cover": f"{fold_str}\\draft_cover.jpg",
            "draft_fold_path": fold_str,
            "draft_id": draft_id,
            "draft_is_ai_shorts": False,
            "draft_is_cloud_temp_draft": False,
            "draft_is_infinite_canvas_draft": False,
            "draft_is_invisible": False,
            "draft_is_pippit_draft": False,
            "draft_is_web_article_video": False,
            "draft_json_file": f"{fold_str}\\draft_content.json",
            "draft_name": args.name,
            "draft_new_version": "",
            "draft_root_path": str(out_root),
            "draft_timeline_materials_size": mat_size,
            "draft_type": "",
            "draft_web_article_video_enter_from": "",
            "pippit_avatar_url": "",
            "pippit_extra_info": "",
            "pippit_id": "",
            "pippit_user_name": "",
            "streaming_edit_draft_ready": True,
            "tm_draft_cloud_completed": "",
            "tm_draft_cloud_entry_id": -1,
            "tm_draft_cloud_modified": 0,
            "tm_draft_cloud_parent_entry_id": -1,
            "tm_draft_cloud_space_id": -1,
            "tm_draft_cloud_user_id": -1,
            "tm_draft_create": now_us,
            "tm_draft_modified": now_us,
            "tm_draft_removed": 0,
            "tm_duration": vid_dur_us,
        }
        rm["all_draft_store"] = [entry] + store
        root_meta_path.write_text(json.dumps(rm, ensure_ascii=False), encoding="utf-8")

    print(f"Da tao du an CapCut: {args.name}")
    print(f"  Thu muc: {draft_dir}")
    print(f"  Video chinh: {video_abs} ({vid_dur_us/1e6:.2f}s)")
    print(f"  Nhac nen: {bgm_abs or 'khong co'} (vol={args.bgm_vol})")
    print(f"  Van ban kich ban: {len(chunks)} doan (dat ngoai khung x=2.5 -> chon thanh chu -> Doc van ban -> 'Giong be' -> Xuat!)")


if __name__ == "__main__":
    main()
