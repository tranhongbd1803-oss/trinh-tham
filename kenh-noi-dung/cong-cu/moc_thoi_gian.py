#!/usr/bin/env python3
"""In mốc thời gian (chapters) cho video theo khung 3 ý, từ file .srt.  python moc_thoi_gian.py video.srt"""
import re, sys
s = open(sys.argv[1], encoding="utf-8").read()
bl = re.findall(r"(\d\d):(\d\d):(\d\d),\d+ --> .*\n(.*)", s)
MOC = [("Ba ý của video", ("Từ câu chuyện ấy", "Từ hai chuyện ấy", "Từ đó, chúng ta", "Mình sẽ trả lời", "Câu trả lời nằm", "Hơn hai nghìn năm trước, Trang Tử", "Người xưa có")),
       ("Ý 1", ("Ý thứ nhất",)), ("Ý 2", ("Ý thứ hai",)), ("Ý 3", ("Ý thứ ba",)),
       ("Tổng kết", ("Xin nhắc lại ba ý", "Mình nhắc lại ba ý"))]
print("0:00 Vấn đề")
for ten, khoa in MOC:
    for h, m, sec, t in bl:
        if t.strip().startswith(khoa):
            print(f"{int(h)*60+int(m)}:{sec} {ten}"); break
