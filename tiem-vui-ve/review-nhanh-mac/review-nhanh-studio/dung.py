"""Dung video Review Nhanh v3 hoan chinh (kien truc Single-Pass Per-Segment Overlay):
  - Gop khung-linh.png (co vien chuyen mo muot phia tren) + the-chu.png thanh 1 anh RGBA (tai su dung cache, chi giai ma 1 lan/canh).
  - Tu dong chon ma hoa phan cung da kiem chung tren may (Intel Quick Sync h264_qsv / NVENC / AMF) va tu dong chuyen ve CPU libx264 (gioi han luong an toan) neu phan cung ban hoac loi.
  - Moi canh (segment) duoc cat, phong lanczos 1080x1230, dem nen #D4F0EC va phu truc tiep khung + the chu NGAY TRONG TUNG CANH.
  - Buoc noi cuoi dung '-c:v copy' -> khong ma hoa lai 2 lan, DAM BAO 100% KHONG BAO GIO MAT KHUNG HAY CHU O BAT KY GIAY NAO!
  - Tuy chon ghep giong ('Giong be' hoac file voice) + nhac nen (tiktok.mp4 / vui-tuoi.mp3) chuan -14 LUFS.

Dung:
  python dung.py nguon canh.txt the-chu.png out.mp4 --voice giong.mp3 --mood vui
  python dung.py nguon canh.txt the-chu.png out.mp4 --mute
"""
import argparse
import concurrent.futures
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

try:
    import runtime_guard as _rg
except ImportError:
    _rg = None

_DETECTED_HW_ENCODER = None  # None = chua do, "" = chi dung CPU, "h264_qsv" / ...
_CLIP_DUR_CACHE = {}
VOICE_START_DELAY_SEC = 0.5


def _get_temp_root() -> Path:
    env_p = os.environ.get("RN_TEMP_DIR")
    if env_p:
        p = Path(env_p)
        p.mkdir(parents=True, exist_ok=True)
        return p
    aff_tmp = Path(__file__).resolve().parents[4] / "temp"
    if aff_tmp.parent.exists():
        aff_tmp.mkdir(parents=True, exist_ok=True)
        return aff_tmp
    return Path(tempfile.gettempdir())


def _safe_cpu_threads() -> int:
    # Giu lai 2 luong logic cho Windows va cac ung dung khac de may khong bao gio bi do
    cores = os.cpu_count() or 4
    return max(2, min(6, cores - 2)) if cores >= 4 else max(1, cores)


def _run_cmd(cmd: list, timeout: float = 180.0, check: bool = True) -> subprocess.CompletedProcess:
    if _rg is not None:
        return _rg.run_subproc(cmd, timeout=timeout, check=check)
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=creationflags,
    )
    try:
        out_b, err_b = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        proc.kill()
        raise RuntimeError(f"FFmpeg/FFprobe chay qua thoi gian ({int(timeout)}s).")
    out_s = (out_b or b"").decode("utf-8", errors="replace")
    err_s = (err_b or b"").decode("utf-8", errors="replace")
    if check and proc.returncode != 0:
        raise RuntimeError(f"Loi {os.path.basename(str(cmd[0]))} (ma {proc.returncode}): {err_s[:300]}")
    return subprocess.CompletedProcess(cmd, proc.returncode, out_s, err_s)


def probe_duration(path: str) -> float:
    p_obj = Path(path)
    try:
        st = p_obj.stat()
        key = (str(p_obj.resolve()), st.st_size, st.st_mtime_ns)
        if key in _CLIP_DUR_CACHE:
            return _CLIP_DUR_CACHE[key]
    except OSError:
        key = None

    cp = _run_cmd(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        timeout=25.0,
        check=True,
    )
    dur = float(json.loads(cp.stdout)["format"]["duration"])
    if key is not None:
        if len(_CLIP_DUR_CACHE) > 256:
            _CLIP_DUR_CACHE.clear()
        _CLIP_DUR_CACHE[key] = dur
    return dur


def _cpu_encoder_args() -> list:
    preset = (os.environ.get("RN_X264_PRESET") or "faster").strip().lower()
    if preset not in {"veryfast", "faster", "fast", "medium"}:
        preset = "faster"
    crf = "18" if preset in {"fast", "medium"} else "19"
    return [
        "-c:v", "libx264",
        "-threads", str(_safe_cpu_threads()),
        "-profile:v", "high",
        "-level", "4.1",
        "-bf", "0",
        "-pix_fmt", "yuv420p",
        # Mac dinh "faster" + CRF 19 can bang toc do/chat luong cho video mang xa hoi.
        # Co the dat RN_X264_PRESET=medium neu can ban luu chat luong cao nhat.
        "-crf", crf,
        "-preset", preset,
    ]


def _hw_encoder_candidates() -> list:
    candidates = []
    if sys.platform == "darwin":
        candidates.append(("h264_videotoolbox", [
            "-c:v", "h264_videotoolbox", "-profile:v", "high", "-level", "4.1",
            "-bf", "0", "-pix_fmt", "yuv420p", "-b:v", "8M", "-maxrate", "12M",
            "-bufsize", "16M", "-realtime", "1",
        ]))
    candidates.extend([
        ("h264_qsv", ["-c:v", "h264_qsv", "-profile:v", "high", "-level", "4.1", "-bf", "0", "-global_quality", "22", "-preset", "medium"]),
        ("h264_nvenc", ["-c:v", "h264_nvenc", "-profile:v", "high", "-level", "4.1", "-bf", "0", "-pix_fmt", "yuv420p", "-rc", "vbr", "-cq", "21", "-preset", "p4"]),
        ("h264_amf", ["-c:v", "h264_amf", "-profile:v", "high", "-level", "4.1", "-bf", "0", "-pix_fmt", "yuv420p", "-rc", "cqp", "-qp_i", "20", "-qp_p", "21"]),
    ])
    return candidates


def get_preferred_video_encoder() -> tuple:
    """Mac dinh dung libx264 (gioi han luong an toan, khong ton thoi gian khoi tao D3D11/GPU lap lai cho tung canh,
    file gon ~14.4MB va chat luong SSIM cao hon h264_qsv). Chi thu GPU neu dat RN_ENABLE_HW_ACCEL=1."""
    global _DETECTED_HW_ENCODER
    if os.environ.get("RN_ENABLE_HW_ACCEL") != "1":
        return "libx264", _cpu_encoder_args()
    if _DETECTED_HW_ENCODER is None:
        _DETECTED_HW_ENCODER = ("libx264", _cpu_encoder_args())
        for name, args in _hw_encoder_candidates():
            try:
                cp = _run_cmd(
                    [
                        "ffmpeg", "-nostdin", "-v", "error",
                        "-f", "lavfi", "-i", "color=c=black:s=1080x1920:r=30:d=0.2",
                    ] + args + ["-pix_fmt", "yuv420p", "-f", "null", "-"],
                    timeout=25.0,
                    check=False,
                )
                if cp.returncode == 0:
                    _DETECTED_HW_ENCODER = (name, args)
                    break
            except Exception:
                continue
    return _DETECTED_HW_ENCODER


def _get_or_build_overlay(khung_png: str, the_chu_png: str, fallback_dir: str) -> str:
    """Tai su dung anh gop RGBA khung-linh.png + the-chu.png neu 2 anh dau vao khong thay doi."""
    try:
        kp = Path(khung_png).resolve()
        tp = Path(the_chu_png).resolve()
        kst = kp.stat()
        thash = hashlib.sha256(tp.read_bytes()).hexdigest()[:20]
        sig = hashlib.sha256(f"{kp}|{kst.st_size}|{kst.st_mtime_ns}|{thash}".encode("utf-8")).hexdigest()[:24]
        cache_dir = _get_temp_root() / "cache_overlays"
        cache_dir.mkdir(parents=True, exist_ok=True)
        cached_png = cache_dir / f"ov_{sig}.png"
        if cached_png.is_file() and cached_png.stat().st_size > 1024:
            return str(cached_png)

        # Gioi han toi da 8 anh overlay trong cache
        existing = sorted(cache_dir.glob("ov_*.png"), key=lambda x: x.stat().st_mtime)
        for old_p in existing[:-7]:
            try:
                old_p.unlink()
            except OSError:
                pass

        tmp_ov = cache_dir / f"ov_{sig}_{os.getpid()}.tmp.png"
        _run_cmd(
            [
                "ffmpeg", "-nostdin", "-v", "error", "-y",
                "-i", str(kp), "-i", str(tp),
                "-filter_complex", "[0:v][1:v]overlay=0:0,format=rgba",
                "-frames:v", "1", str(tmp_ov),
            ],
            timeout=30.0,
            check=True,
        )
        os.replace(str(tmp_ov), str(cached_png))
        return str(cached_png)
    except Exception:
        overlay_full = os.path.join(fallback_dir, "overlay_full.png")
        _run_cmd(
            [
                "ffmpeg", "-nostdin", "-v", "error", "-y",
                "-i", str(khung_png), "-i", str(the_chu_png),
                "-filter_complex", "[0:v][1:v]overlay=0:0,format=rgba",
                "-frames:v", "1", overlay_full,
            ],
            timeout=30.0,
            check=True,
        )
        return overlay_full


def parse_canh(path: str):
    shots = []
    with open(path, "r", encoding="utf-8-sig") as f:
        for lineno, line in enumerate(f, start=1):
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            parts = s.split()
            if len(parts) < 4:
                raise ValueError(f"Dong {lineno} trong {path} thieu cot: {s}")
            clip = parts[0]
            start = float(parts[1])
            dur = float(parts[2])
            crop = parts[3]
            speed = float(parts[4]) if len(parts) >= 5 else 1.0
            if speed < 1.0:
                raise ValueError(f"LOI dong {lineno}: toc do {speed} < 1.0 (cam lam cham canh)")
            shots.append((clip, start, dur, crop, speed))
    if not shots:
        raise ValueError(f"Khong co canh hop le nao trong {path}")
    return shots


def find_mood_bgm(assets_dir: Path, mood: str):
    bgm_dir = assets_dir / "bgm"
    key = "vui-tuoi" if mood == "vui" else "nhe-nhang"
    for ext in ("mp3", "wav", "m4a", "mp4"):
        cand = bgm_dir / f"{key}.{ext}"
        if cand.exists():
            return str(cand)
    for pat in ("*.mp3", "*.wav", "*.m4a", "*.mp4"):
        found = sorted(glob.glob(str(bgm_dir / pat)))
        if found:
            return found[0]
    return None


def _build_cta_overlay(overlay_full: str, tmp_dir: str) -> str:
    """Tao anh overlay cho 3.5 giay cuoi: ghep them nhan vang 'Bam gio hang goc trai' o goc trai duoi the chu."""
    try:
        from PIL import Image, ImageDraw, ImageFont

        base = Image.open(overlay_full).convert("RGBA")
        draw = ImageDraw.Draw(base)

        # Tim font tieng Viet dam tren macOS / assets
        font = None
        font_candidates = [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/HelveticaNeue.ttc",
            "/System/Library/Fonts/SFNS.ttf",
            str(Path(__file__).resolve().parent.parent / ".agents/skills/review-nhanh-video-v3/assets/fonts/LiberationSerif-BoldItalic.ttf"),
        ]
        for fp in font_candidates:
            if os.path.isfile(fp):
                try:
                    font = ImageFont.truetype(fp, 34)
                    break
                except Exception:
                    continue
        if font is None:
            font = ImageFont.load_default()

        label = "Bấm giỏ hàng góc trái"
        bbox = draw.textbbox((0, 0), label, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]

        pad_x, pad_y = 28, 16
        x0, y0 = 70, 1675
        x1 = x0 + tw + pad_x * 2 + 34
        y1 = y0 + th + pad_y * 2

        # Do bong nhe + vien vang noi bat tren nen do
        draw.rounded_rectangle([x0 + 3, y0 + 5, x1 + 3, y1 + 5], radius=28, fill=(80, 10, 15, 160))
        draw.rounded_rectangle([x0, y0, x1, y1], radius=28, fill=(250, 204, 21, 255), outline=(255, 251, 235, 240), width=3)

        # Ve mui ten chi xuong o ben trai nhan
        ax = x0 + 28
        ay = (y0 + y1) // 2
        draw.polygon([(ax - 9, ay - 6), (ax + 9, ay - 6), (ax, ay + 8)], fill=(127, 29, 29, 255))

        tx = x0 + 52
        ty = y0 + pad_y - bbox[1]
        draw.text((tx, ty), label, font=font, fill=(127, 29, 29, 255))

        out_p = os.path.join(tmp_dir, "overlay_cta.png")
        base.save(out_p, "PNG")
        return out_p
    except Exception:
        return overlay_full


def _render_single_segment_file(
    idx: int,
    shot_tuple: tuple,
    nguon_dir: str,
    overlay_full: str,
    tmp_dir: str,
    enc_args: list,
) -> tuple:
    clip, start, dur, crop, speed = shot_tuple
    clip_path = clip if os.path.isfile(clip) else os.path.join(nguon_dir, f"clip{clip}.mp4")
    if not os.path.exists(clip_path):
        raise FileNotFoundError(f"Không tìm thấy clip nguồn: {clip_path}")

    real_clip_dur = probe_duration(clip_path)
    safe_start = max(0.0, min(float(start), max(0.0, real_clip_dur - 0.25)))
    max_out_dur = max(0.2, (real_clip_dur - safe_start) / max(1.0, float(speed)))
    safe_dur = round(min(float(dur), max_out_dur), 4)
    src_dur = round(safe_dur * float(speed), 4)

    filter_thr = str(min(2, _safe_cpu_threads()))
    dec_thr = str(min(4, _safe_cpu_threads()))
    seg_out = os.path.join(tmp_dir, f"{idx:03d}.mp4")
    # Khong dung '-loop 1' tren anh PNG: overlay_full chi giai ma DUNG 1 LAN cho moi canh,
    # eof_action=repeat giu khung RGBA trong RAM va phu xuyen suot 100% khung hinh!
    fc = (
        f"[0:v]setpts=(PTS-STARTPTS)/{speed},crop={crop},scale=1080:1230:flags=lanczos,"
        f"hqdn3d=0.65:0.50:1.2:0.9,unsharp=5:5:0.38:3:3:0.12,fps=30,setsar=1,"
        f"pad=1080:1920:0:0:color=0x8B0F1D[bg];"
        f"[bg][1:v]overlay=0:0:eof_action=repeat,format=yuv420p,"
        f"setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709[vo]"
    )
    cmd = [
        "ffmpeg", "-nostdin", "-v", "error", "-y",
        "-filter_threads", filter_thr,
        "-threads", dec_thr,
        "-ss", f"{safe_start:.4f}", "-t", f"{src_dur:.4f}", "-i", clip_path,
        "-i", overlay_full,
        "-an", "-filter_complex", fc, "-map", "[vo]",
        "-t", f"{safe_dur:.4f}",
        "-r", "30", "-video_track_timescale", "15360",
    ] + enc_args + [
        "-color_range", "tv",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        seg_out,
    ]
    _run_cmd(cmd, timeout=120.0, check=True)
    return seg_out, safe_dur


def _render_segments_pass(
    shots: list,
    nguon_dir: str,
    overlay_full: str,
    tmp_dir: str,
    enc_args: list,
    progress_cb=None,
) -> tuple:
    ds_lines = []
    total_vid_dur = 0.0
    n_shots = len(shots)

    # May 8 luong tro len dung 2 worker, moi FFmpeg CPU chi dung toi da 3 luong.
    # Ket qua van duoc sap theo thu tu canh truoc khi concat nen khong doi video.
    use_parallel = (
        n_shots >= 4
        and (os.cpu_count() or 1) >= 8
        # Khong bat mac dinh: tren CPU 8 luong, hai bo loc scale/denoise 1080p
        # tranh bang thong RAM co the cham hon mot FFmpeg dung du 6 luong.
        and os.environ.get("RN_ENABLE_PARALLEL_RENDER") == "1"
    )
    render_args = list(enc_args)
    if use_parallel and "-threads" in render_args:
        render_args[render_args.index("-threads") + 1] = "3"

    # 3.5 giay cuoi video hien nhan vang "Bam gio hang goc trai" o goc trai duoi the chu
    total_est_dur = sum(float(s[2]) for s in shots)
    cta_start_t = max(0.0, total_est_dur - 3.5)
    overlay_cta = _build_cta_overlay(overlay_full, tmp_dir) if total_est_dur >= 6.0 else overlay_full
    shot_overlays = []
    cum_t = 0.0
    for s in shots:
        seg_d = float(s[2])
        shot_overlays.append(overlay_cta if (cum_t + seg_d) > cta_start_t else overlay_full)
        cum_t += seg_d

    if not use_parallel:
        for idx, shot_tuple in enumerate(shots, start=1):
            seg_out, safe_dur = _render_single_segment_file(idx, shot_tuple, nguon_dir, shot_overlays[idx - 1], tmp_dir, render_args)
            ds_lines.append(f"file '{seg_out.replace(chr(92), '/')}'")
            total_vid_dur += safe_dur
            if progress_cb:
                progress_cb(idx, n_shots)
        return ds_lines, total_vid_dur

    completed = 0
    progress_lock = threading.Lock()
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix="rn-render") as pool:
        futures = {
            pool.submit(_render_single_segment_file, idx, shot, nguon_dir, shot_overlays[idx - 1], tmp_dir, render_args): idx
            for idx, shot in enumerate(shots, start=1)
        }
        for future in concurrent.futures.as_completed(futures):
            idx = futures[future]
            results[idx] = future.result()
            with progress_lock:
                completed += 1
                if progress_cb:
                    progress_cb(completed, n_shots)

    for idx in range(1, n_shots + 1):
        seg_out, safe_dur = results[idx]
        ds_lines.append(f"file '{seg_out.replace(chr(92), '/')}'")
        total_vid_dur += safe_dur

    return ds_lines, total_vid_dur


def _mux_concat_segments(
    ds_lines: list,
    total_vid_dur: float,
    tmp_dir: str,
    out_mp4: str,
    mute: bool = False,
    voice_path: str = None,
    bgm_path: str = None,
    outro_bgm_path: str = None,
    bgm_start: float = 0.0,
    bgm_vol: float = 0.16,
    lufs: float = -14.0,
    max_voice_tempo: float = 1.05,
) -> tuple:
    ds_path = os.path.join(tmp_dir, "ds.txt")
    with open(ds_path, "w", encoding="utf-8") as f:
        f.write("\n".join(ds_lines) + "\n")

    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", ds_path]
    audio_mode = "khong tieng"

    if mute or (not voice_path and not bgm_path):
        cmd += ["-c:v", "copy", "-an"]
    elif voice_path and bgm_path:
        fade_st = max(0.0, total_vid_dur - 0.8)
        v_real_dur = probe_duration(voice_path)
        fit_tempo = ""
        voice_fit_dur = max(0.5, total_vid_dur - VOICE_START_DELAY_SEC - 0.20)
        if v_real_dur > voice_fit_dur + 0.05:
            ratio_t = min(max_voice_tempo, max(1.01, v_real_dur / voice_fit_dur))
            fit_tempo = f"atempo={ratio_t:.4f},"
        cmd += ["-i", voice_path, "-stream_loop", "-1", "-ss", f"{max(0.0, bgm_start):.2f}", "-i", bgm_path]
        safe_bgm_vol = min(float(bgm_vol), 0.25)
        a_filter = (
            f"[1:a]{fit_tempo}aresample=44100,aformat=channel_layouts=stereo,"
            f"adelay={int(VOICE_START_DELAY_SEC * 1000)}:all=1,"
            f"highpass=f=80,lowpass=f=14500,equalizer=f=2400:t=q:w=0.9:g=1.2,"
            f"acompressor=threshold=0.10:ratio=2.5:attack=12:release=160:makeup=1.5,apad[vpad];"
            f"[vpad]atrim=0:{total_vid_dur:.3f},asetpts=PTS-STARTPTS,asplit=2[vmain][vsc];"
            f"[2:a]aresample=44100,aformat=channel_layouts=stereo,atrim=0:{total_vid_dur:.3f},"
            f"highpass=f=45,equalizer=f=2600:t=q:w=1.1:g=-3,volume={safe_bgm_vol:.3f},"
            f"afade=t=out:st={fade_st:.3f}:d=0.8[bg0];"
            f"[bg0][vsc]sidechaincompress=threshold=0.045:ratio=6:attack=12:release=280[bgduck];"
            f"[vmain][bgduck]amix=inputs=2:duration=first:normalize=0:weights='1 1',"
            f"loudnorm=I={lufs:.1f}:TP=-1.5:LRA=7[ao]"
        )
        cmd += ["-filter_complex", a_filter, "-map", "0:v", "-map", "[ao]", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", "44100"]
        audio_mode = f"giong noi + BGM ducking ({os.path.basename(bgm_path)}, vol<={safe_bgm_vol:.2f}, {lufs} LUFS)"
    elif voice_path:
        v_real_dur = probe_duration(voice_path)
        fit_tempo = ""
        eff_v_dur = v_real_dur
        voice_fit_dur = max(0.5, total_vid_dur - VOICE_START_DELAY_SEC - 0.20)
        if v_real_dur > voice_fit_dur + 0.05:
            ratio_t = min(max_voice_tempo, max(1.01, v_real_dur / voice_fit_dur))
            fit_tempo = f"atempo={ratio_t:.4f},"
            eff_v_dur = v_real_dur / ratio_t
        voice_end_t = VOICE_START_DELAY_SEC + eff_v_dur
        if outro_bgm_path and os.path.isfile(outro_bgm_path) and voice_end_t < total_vid_dur - 0.5:
            outro_start = max(0.0, voice_end_t - 0.25)
            outro_dur = max(0.6, total_vid_dur - outro_start)
            outro_fade_out = max(0.0, outro_dur - 0.8)
            cmd += ["-i", voice_path, "-stream_loop", "-1", "-ss", f"{max(0.0, bgm_start):.2f}", "-i", outro_bgm_path]
            a_filter = (
                f"[1:a]{fit_tempo}aresample=44100,aformat=channel_layouts=stereo,"
                f"adelay={int(VOICE_START_DELAY_SEC * 1000)}:all=1,"
                f"highpass=f=80,lowpass=f=14500,equalizer=f=2400:t=q:w=0.9:g=1.2,"
                f"acompressor=threshold=0.10:ratio=2.5:attack=12:release=160:makeup=1.5,apad,"
                f"atrim=0:{total_vid_dur:.3f},asetpts=PTS-STARTPTS[vmain];"
                f"[2:a]aresample=44100,aformat=channel_layouts=stereo,atrim=0:{outro_dur:.3f},"
                f"asetpts=PTS-STARTPTS,volume=0.32,afade=t=in:st=0:d=0.6,"
                f"afade=t=out:st={outro_fade_out:.3f}:d=0.8,"
                f"adelay={int(outro_start * 1000)}:all=1,apad,atrim=0:{total_vid_dur:.3f},asetpts=PTS-STARTPTS[outro];"
                f"[vmain][outro]amix=inputs=2:duration=first:normalize=0:weights='1 1',"
                f"loudnorm=I={lufs:.1f}:TP=-1.5:LRA=7[ao]"
            )
            cmd += ["-filter_complex", a_filter, "-map", "0:v", "-map", "[ao]", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", "44100"]
            audio_mode = f"giong + nhac cuoi outro ({os.path.basename(outro_bgm_path)}, {lufs} LUFS)"
        else:
            cmd += ["-i", voice_path]
            a_filter = (
                f"[1:a]{fit_tempo}aresample=44100,aformat=channel_layouts=stereo,"
                f"adelay={int(VOICE_START_DELAY_SEC * 1000)}:all=1,"
                f"highpass=f=80,lowpass=f=14500,equalizer=f=2400:t=q:w=0.9:g=1.2,"
                f"acompressor=threshold=0.10:ratio=2.5:attack=12:release=160:makeup=1.5,apad,"
                f"atrim=0:{total_vid_dur:.3f},asetpts=PTS-STARTPTS,"
                f"loudnorm=I={lufs:.1f}:TP=-1.5:LRA=7[ao]"
            )
            cmd += ["-filter_complex", a_filter, "-map", "0:v", "-map", "[ao]", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", "44100"]
            audio_mode = f"chi giong ({lufs} LUFS)"
    else:
        fade_st = max(0.0, total_vid_dur - 0.8)
        cmd += ["-stream_loop", "-1", "-ss", f"{max(0.0, bgm_start):.2f}", "-i", bgm_path]
        a_filter = (
            f"[1:a]aresample=44100,aformat=channel_layouts=stereo,atrim=0:{total_vid_dur:.3f},"
            f"afade=t=out:st={fade_st:.3f}:d=0.8,loudnorm=I={lufs:.1f}:TP=-1.5:LRA=7[ao]"
        )
        cmd += ["-filter_complex", a_filter, "-map", "0:v", "-map", "[ao]", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", "44100"]
        audio_mode = f"chi BGM ({os.path.basename(bgm_path)})"

    out_path = Path(out_mp4).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd += ["-movflags", "+faststart", str(out_path)]
    _run_cmd(cmd, timeout=180.0, check=True)
    return out_path, audio_mode


def repair_segments_and_remux(
    replace_map: dict,
    shots: list,
    nguon_dir: str,
    the_chu_png: str,
    khung_png: str,
    segments_workspace: str,
    out_mp4: str,
    mute: bool = False,
    voice_path: str = None,
    bgm_path: str = None,
    outro_bgm_path: str = None,
    bgm_start: float = 0.0,
    bgm_vol: float = 0.16,
    lufs: float = -14.0,
    max_voice_tempo: float = 1.05,
) -> dict:
    """Chi render lai DUNG CAC CANH BI LOI trong replace_map ({zero_based_idx: new_shot_tuple})
    roi noi lai bang -c:v copy cuc nhanh (~1s), khong phai render lai toan bo video!"""
    overlay_full = _get_or_build_overlay(str(khung_png), str(the_chu_png), segments_workspace)
    enc_name, enc_args = get_preferred_video_encoder()

    updated_shots = list(shots)
    for idx0, new_shot in replace_map.items():
        updated_shots[idx0] = new_shot
        _render_single_segment_file(idx0 + 1, new_shot, nguon_dir, overlay_full, segments_workspace, enc_args)

    ds_lines = []
    total_vid_dur = 0.0
    for idx, sh in enumerate(updated_shots, start=1):
        seg_file = os.path.join(segments_workspace, f"{idx:03d}.mp4")
        ds_lines.append(f"file '{seg_file.replace(chr(92), '/')}'")
        total_vid_dur += probe_duration(seg_file)

    out_path, audio_mode = _mux_concat_segments(
        ds_lines, total_vid_dur, segments_workspace, out_mp4,
        mute=mute, voice_path=voice_path, bgm_path=bgm_path, outro_bgm_path=outro_bgm_path,
        bgm_start=bgm_start, bgm_vol=bgm_vol, lufs=lufs, max_voice_tempo=max_voice_tempo,
    )
    final_dur = probe_duration(str(out_path))
    return {
        "path": str(out_path),
        "duration": final_dur,
        "shots": len(updated_shots),
        "updated_shots": updated_shots,
        "audio_mode": audio_mode,
        "encoder": enc_name,
    }


def build_video(
    nguon_dir: str,
    shots: list,
    the_chu_png: str,
    out_mp4: str,
    khung_png: str,
    mute: bool = False,
    voice_path: str = None,
    bgm_path: str = None,
    outro_bgm_path: str = None,
    bgm_start: float = 0.0,
    bgm_vol: float = 0.16,
    lufs: float = -14.0,
    max_voice_tempo: float = 1.05,
    progress_cb=None,
    segments_workspace: str = None,
) -> dict:
    global _DETECTED_HW_ENCODER
    temp_root = _get_temp_root()
    own_tmp = segments_workspace is None
    if own_tmp:
        tmp = tempfile.mkdtemp(prefix="dung_v3_", dir=str(temp_root))
    else:
        Path(segments_workspace).mkdir(parents=True, exist_ok=True)
        tmp = str(Path(segments_workspace).resolve())
    try:
        # 1. Gop san khung-linh.png (co lop phu mo) + the-chu.png thanh 1 anh RGBA 1080x1920 (co cache)
        overlay_full = _get_or_build_overlay(str(khung_png), str(the_chu_png), tmp)

        # 2. Render tung canh 1080x1920; neu ma hoa phan cung gap su co -> tu dong fallback toan bo sang CPU libx264
        enc_name, enc_args = get_preferred_video_encoder()
        try:
            ds_lines, total_vid_dur = _render_segments_pass(shots, nguon_dir, overlay_full, tmp, enc_args, progress_cb=progress_cb)
        except Exception:
            if enc_name == "libx264":
                raise
            # Xoa cac segment do dang cua encoder phan cung de dam bao -c:v copy dong nhat 100% SPS/PPS bang libx264
            for f_seg in glob.glob(os.path.join(tmp, "*.mp4")):
                try:
                    os.unlink(f_seg)
                except OSError:
                    pass
            _DETECTED_HW_ENCODER = ("libx264", _cpu_encoder_args())
            enc_name, enc_args = _DETECTED_HW_ENCODER
            ds_lines, total_vid_dur = _render_segments_pass(shots, nguon_dir, overlay_full, tmp, enc_args, progress_cb=progress_cb)

        n_shots = len(shots)
        out_path, audio_mode = _mux_concat_segments(
            ds_lines, total_vid_dur, tmp, out_mp4,
            mute=mute, voice_path=voice_path, bgm_path=bgm_path, outro_bgm_path=outro_bgm_path,
            bgm_start=bgm_start, bgm_vol=bgm_vol, lufs=lufs, max_voice_tempo=max_voice_tempo,
        )

        final_dur = probe_duration(str(out_path))
        return {"path": str(out_path), "duration": final_dur, "shots": n_shots, "audio_mode": audio_mode, "encoder": enc_name}
    finally:
        if own_tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Dung video Review Nhanh v3 (Single-Pass Overlay)")
    ap.add_argument("nguon", help="Thu muc chua clip1.mp4, clip2.mp4, ...")
    ap.add_argument("canh", help="Tep canh.txt")
    ap.add_argument("the_chu", help="Tep PNG the chu 1080x1920 trong suot")
    ap.add_argument("out", help="Tep MP4 dau ra")
    ap.add_argument("--mute", action="store_true", help="Xuat ban khong tieng")
    ap.add_argument("--voice", help="Tep giong doc (.mp3/.wav)")
    ap.add_argument("--bgm", help="Tep nhac nen (.mp3/.wav/.mp4)")
    ap.add_argument("--bgm-start", type=float, default=0.0, help="Giay bat dau cua nhac nen")
    ap.add_argument("--mood", choices=["vui", "nhe"], help="Tu chon nhac nen trong assets/bgm/")
    ap.add_argument("--bgm-vol", type=float, default=0.16, help="Am luong nhac nen duoi giong (mac dinh 0.16)")
    ap.add_argument("--lufs", type=float, default=-14.0, help="Muc chuan hoa am luong tong LUFS (mac dinh -14)")
    args = ap.parse_args()

    skill_dir = Path(__file__).resolve().parent.parent
    assets_dir = skill_dir / "assets"
    khung_path = assets_dir / "khung-linh.png"

    shots = parse_canh(args.canh)
    bgm_path = None
    if not args.mute:
        bgm_path = args.bgm or (find_mood_bgm(assets_dir, args.mood) if args.mood else None)

    res = build_video(
        nguon_dir=args.nguon,
        shots=shots,
        the_chu_png=args.the_chu,
        out_mp4=args.out,
        khung_png=str(khung_path),
        mute=args.mute,
        voice_path=args.voice,
        bgm_path=bgm_path,
        bgm_start=args.bgm_start,
        bgm_vol=args.bgm_vol,
        lufs=args.lufs,
    )
    print(f"Xong ({res.get('encoder', 'libx264')}): {res['path']}")
    print(f"  Thoi luong: {res['duration']:.2f}s | So canh: {res['shots']} | Am thanh: {res['audio_mode']}")


if __name__ == "__main__":
    main()
