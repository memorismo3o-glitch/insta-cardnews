import datetime as dt
from PIL import Image, ImageDraw
import post

d = dt.date(2026, 12, 10)
assert post.is_due(None, d)
assert post.is_due("2026-12-09", d)        # 어제 올림 → 오늘 올림
assert not post.is_due("2026-12-10", d)    # 오늘 이미 올림 → 건너뜀
assert post.is_due("2026-11-30", dt.date(2026, 12, 1))  # 월 넘어가도 OK

draw = ImageDraw.Draw(Image.new("RGB", (10, 10)))
f = post.font(56)
lines = post.wrap(draw, "아주긴한국어단어가한줄을넘어가는경우에도잘리는지확인합니다 그리고 띄어쓰기", f, 400)
assert all(draw.textlength(l, font=f) <= 400 for l in lines) and "".join(lines).replace(" ", "") == \
    "아주긴한국어단어가한줄을넘어가는경우에도잘리는지확인합니다그리고띄어쓰기"

rows = post.load_rows("sample.csv")
assert len(rows) == 2 and len(rows[0]["cards"]) == 3 and len(rows[1]["cards"]) == 2
print("ok")
