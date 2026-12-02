import datetime as dt, os, tempfile
from pathlib import Path
from PIL import Image
import post

HERE = Path(__file__).resolve().parent
d = dt.date(2026, 12, 10)
assert post.is_due(None, d)
assert post.is_due("2026-12-09", d)        # 어제 올림 → 오늘 올림
assert not post.is_due("2026-12-10", d)    # 오늘 이미 올림 → 건너뜀

assert post.clamp_ratio(3000, 4000) == 0.8   # 3:4 휴대폰 세로 사진 → 4:5
assert post.clamp_ratio(4000, 1000) == 1.91  # 파노라마
assert post.clamp_ratio(1080, 1080) == 1.0   # 정사각형은 그대로

with tempfile.TemporaryDirectory() as tmp:
    os.chdir(tmp)
    for folder in ["10_c", "2_b", "1_a"]:
        Path("올릴것", folder).mkdir(parents=True)
    a = Path("올릴것/1_a")
    Image.new("RGB", (3000, 4000), "red").save(a / "10.png")
    Image.new("RGB", (4000, 1000), "blue").save(a / "2.jpg")
    (a / "캡션.txt").write_text("안녕 #테스트", "utf-8-sig")
    Path("올릴것/여기에_게시물_폴더를_올리세요.txt").write_text("x")

    assert post.next_post({"posted": []}).name == "1_a"
    assert post.next_post({"posted": ["1_a"]}).name == "2_b"     # 숫자 순서 (10_c 보다 먼저)
    assert post.next_post({"posted": ["1_a", "2_b", "10_c"]}) is None
    assert post.next_post({"posted": []}, "10_c").name == "10_c"   # 앱이 보낸 폴더는 순서와 상관없이 그 폴더
    for bad, state in [("없는폴더", []), ("..", []), ("1_a/../2_b", []), ("2_b", ["2_b"])]:
        try:
            post.next_post({"posted": state}, bad)
            raise AssertionError(f"거절해야 함: {bad}")
        except SystemExit:
            pass

    images, caption = post.read_post(a)
    assert [p.name for p in images] == ["2.jpg", "10.png"] and caption == "안녕 #테스트"
    out = post.convert_all(images, Path("out"))
    sizes = [Image.open(p).size for p in out]
    assert sizes == [(1080, 565), (1080, 1350)], sizes          # 파노라마는 1.91:1, 세로는 4:5로 잘림
    assert all(Image.open(p).format == "JPEG" for p in out)
    os.chdir(HERE)  # 윈도우는 폴더 안에 있으면 임시 폴더를 못 지움

# SVG 카드뉴스: 앱처럼 viewBox 420x525 + 1080x1350 크기, 한글 글자, webp 그림
import base64, io
buf = io.BytesIO(); Image.new("RGB", (40, 40), (255, 0, 0)).save(buf, "WEBP")
webp = base64.b64encode(buf.getvalue()).decode()
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1080" height="1350" viewBox="0 0 420 525">
<rect width="420" height="525" style="fill:#273251"/>
<text x="28" y="95" fill="#ffffff" font-size="25" font-weight="700" font-family="Malgun Gothic,Noto Sans JP,Noto Sans KR,sans-serif">대구 탐험 카드뉴스</text>
<image xlink:href="data:image/webp;base64,{webp}" x="210" y="300" width="100" height="100"/></svg>'''
browser = next((b for b in post.BROWSERS if b and (post.shutil.which(b) or Path(b).exists())), None)
if browser:
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp, "sns_01.svg"); src.write_text(svg, "utf-8")
        assert post.svg_size(src) == (1080, 1350)
        dst = Path(tmp, "01.jpg"); post.to_jpeg(src, dst)
        img = Image.open(dst)
        assert img.format == "JPEG" and img.size == (1080, 1350), img.size
        r, g, b = img.getpixel((round(260 * 1080 / 420), round(350 * 1350 / 525)))  # webp 그림 가운데
        assert r > 200 and g < 60 and b < 60, (r, g, b)
        title = img.crop((70, 170, 900, 250)).convert("L")
        assert title.getextrema()[1] > 200, "한글 제목이 그려지지 않음"   # 어두운 배경 위 흰 글자
        assert not Path(tmp, "01.svg.png").exists()                   # 중간 PNG 정리됨
else:
    print("건너뜀: 크롬/엣지가 없어 SVG 시험을 하지 않음")

# 같은 날 재시도: 이미 저장된 사진을 다시 push 해도 실패하지 않아야 함
import subprocess
with tempfile.TemporaryDirectory() as tmp:
    run = lambda *a: subprocess.run(a, cwd=tmp, check=True, capture_output=True)
    run("git", "init", "-q", "--bare", "remote.git")
    run("git", "clone", "-q", "remote.git", "work")
    os.chdir(Path(tmp, "work"))
    try:
        Path("seed").write_text("x")
        post.git("add", "seed"); post.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "seed")
        post.git("push", "-q", "-u", "origin", "HEAD")  # 실제 저장소처럼 원격 브랜치가 있는 상태
        Path("a.jpg").write_text("x")
        sha1 = post.push([Path("a.jpg")], "first")
        sha2 = post.push([Path("a.jpg")], "retry")   # 바뀐 게 없음
        assert sha1 == sha2
    finally:
        os.chdir(HERE)
print("ok")
