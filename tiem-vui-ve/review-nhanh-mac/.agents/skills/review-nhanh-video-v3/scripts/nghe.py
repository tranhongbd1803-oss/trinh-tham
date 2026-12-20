"""Chep loi cac clip nguon (tieng Viet) co moc giay de tim loi dung chung.
Dung: python nghe.py nguon/clip1.mp4 nguon/clip2.mp4 ... > nguon/loi-nguon.txt
Can cai 1 lan: pip install faster-whisper
"""
import glob
import os
import subprocess
import sys

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")


def main() -> None:
    if len(sys.argv) < 2:
        print("Dung: python nghe.py <clip1.mp4> [clip2.mp4 ...]")
        sys.exit(1)

    try:
        import numpy as np
        from faster_whisper import WhisperModel
    except ImportError:
        print("LOI: Chua cai faster-whisper hoac numpy.")
        print("Cai dat nhanh: pip install faster-whisper")
        sys.exit(1)

    # Ho tro glob pattern tren Windows (vd: nguon/clip*.mp4)
    files = []
    for arg in sys.argv[1:]:
        matched = sorted(glob.glob(arg))
        files.extend(matched if matched else [arg])

    model = WhisperModel("medium", device="cpu", compute_type="int8")
    for f in files:
        raw = subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-i", f, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
            capture_output=True,
        ).stdout
        if not raw:
            print(f"== {os.path.basename(f)} (khong co am thanh)", flush=True)
            continue
        audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
        segs, _ = model.transcribe(audio, language="vi", beam_size=5)
        print(f"== {os.path.basename(f)} {round(len(audio)/16000, 1)}s", flush=True)
        for s in segs:
            txt = s.text.strip()
            if txt:
                print(f"[{s.start:.1f}-{s.end:.1f}] {txt}", flush=True)


if __name__ == "__main__":
    main()
