"""Tai clip tu Google Drive theo ID tep (khong gioi han 10 MB).
Dung: python tai_drive.py <thu_muc_ra> <id1> <id2> ...
Luu thanh clip1.mp4, clip2.mp4, ... va kiem tra header MP4 that (ftyp).
"""
import os
import sys
import urllib.request


def download_file(file_id: str, dest: str) -> None:
    url = f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=300) as resp, open(dest, "wb") as f:
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            f.write(chunk)


def is_mp4(path: str) -> bool:
    try:
        with open(path, "rb") as f:
            head = f.read(32)
        return b"ftyp" in head
    except OSError:
        return False


def main() -> None:
    if len(sys.argv) < 3:
        print("Dung: python tai_drive.py <thu_muc_ra> <id1> [id2 ...]")
        sys.exit(1)
    out_dir = sys.argv[1]
    ids = sys.argv[2:]
    os.makedirs(out_dir, exist_ok=True)
    ok_count = 0
    for idx, fid in enumerate(ids, start=1):
        dest = os.path.join(out_dir, f"clip{idx}.mp4")
        try:
            download_file(fid, dest)
            size = os.path.getsize(dest)
            valid = is_mp4(dest)
            status = "MP4 OK" if valid else "CANH BAO: khong phai MP4 (kiem tra quyen chia se / mang)"
            if valid:
                ok_count += 1
            print(f"clip{idx}.mp4  {size:,} byte  [{status}]")
        except Exception as e:
            print(f"clip{idx}.mp4  LOI TAI: {e}")
    print(f"Hoan tat: tai hop le {ok_count}/{len(ids)} clip vao {out_dir}")


if __name__ == "__main__":
    main()
