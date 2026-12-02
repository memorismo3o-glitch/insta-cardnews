"""'올릴것' 폴더의 다음 게시물 폴더 하나를 인스타그램에 캐러셀로 올린다.

올릴것/
  01_대구가을여행/
     1.jpg 2.jpg ...   ← 파일 이름 순서대로 (최대 10장)
     캡션.txt          ← 캡션 (없으면 캡션 없이)
게시물 폴더는 이름 순서대로 하루에 하나씩 올라가고, 올린 폴더 이름은 state.json에 기록된다.

사용: python post.py             # 오늘 아직 안 올렸으면 올림
      FOLDER=폴더이름 python post.py  # 그 폴더를 지금 바로 올림 (앱의 "인스타 보내기")
      python post.py --preview   # 다음에 올라갈 사진을 preview/ 에 변환만 해 봄 (업로드 안 함)
"""
import datetime as dt, json, os, re, shutil, subprocess, sys, tempfile, time
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote

import requests
from PIL import Image, ImageOps

EVERY_DAYS = 1  # 며칠마다 올릴지 (1 = 매일)
KST = dt.timezone(dt.timedelta(hours=9))
POSTS = Path("올릴것")
STATE = Path("state.json")
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".svg"}
BROWSERS = [os.environ.get("CHROME_PATH", ""), "google-chrome", "chromium", "chromium-browser", "chrome",
            "C:/Program Files/Google/Chrome/Application/chrome.exe",
            "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"]
MAX_W = 1080
API = "https://graph.facebook.com/v27.0"  # 페이스북 페이지 연동 방식 (페이지 토큰은 만료 없음)


def natural_key(p):
    # 1, 2, 10 순서가 되도록 (그냥 정렬하면 1, 10, 2)
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def next_post(state, name=None):
    folders = sorted((p for p in POSTS.iterdir() if p.is_dir()), key=natural_key) if POSTS.exists() else []
    if name:  # 앱이 보낸 폴더 하나만. 올릴것 바로 아래 폴더만 받는다 ('..' 같은 이름 거절)
        if POSTS / name not in folders:
            sys.exit(f"'올릴것/{name}' 폴더가 없습니다.")
        if name in state["posted"]:
            sys.exit(f"'{name}'은(는) 이미 올렸습니다.")
        return POSTS / name
    return next((f for f in folders if f.name not in state["posted"]), None)


def read_post(folder):
    images = sorted((p for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXT), key=natural_key)
    if not images:
        sys.exit(f"'{folder.name}' 폴더에 사진이 없습니다. (jpg/png/webp/svg)")
    if len(images) > 10:
        sys.exit(f"'{folder.name}' 폴더 사진이 {len(images)}장입니다. 인스타는 최대 10장까지라 줄여 주세요.")
    cap = folder / "캡션.txt"
    return images, cap.read_text("utf-8-sig").strip() if cap.exists() else ""


def clamp_ratio(w, h):
    # 인스타 허용 비율(가로/세로)은 4:5(0.8) ~ 1.91:1. 벗어나면 앱처럼 가운데를 잘라 맞춤
    return min(max(w / h, 0.8), 1.91)


def svg_size(src):
    root = ET.parse(src).getroot()
    w, h = root.get("width", ""), root.get("height", "")
    if re.fullmatch(r"[\d.]+(px)?", w) and re.fullmatch(r"[\d.]+(px)?", h):
        return round(float(w.rstrip("px"))), round(float(h.rstrip("px")))
    vb = (root.get("viewBox") or "").replace(",", " ").split()
    if len(vb) == 4:  # 크기에 mm 같은 단위가 있으면 viewBox 비율로 가로 1080px에 맞춤
        return MAX_W, round(MAX_W * float(vb[3]) / float(vb[2]))
    sys.exit(f"SVG 크기를 알 수 없습니다: {src} (width·height 또는 viewBox 필요)")


def render_svg(src, png):
    # 카드뉴스 SVG(한글 글꼴·webp 그림 포함)는 브라우저로 그려야 미리보기와 같게 나옴
    browser = next((b for b in BROWSERS if b and (shutil.which(b) or Path(b).exists())), None)
    if not browser:
        sys.exit("SVG를 그릴 크롬/엣지를 찾지 못했습니다. CHROME_PATH 환경변수에 경로를 넣어 주세요.")
    w, h = svg_size(src)
    with tempfile.TemporaryDirectory() as profile:  # 이미 열린 브라우저와 섞이지 않게 따로 실행
        subprocess.run([shutil.which(browser) or browser, "--headless=new", "--disable-gpu", "--no-sandbox",
                        "--hide-scrollbars", "--force-device-scale-factor=1", f"--user-data-dir={profile}",
                        f"--window-size={w},{h}", f"--screenshot={Path(png).resolve()}", Path(src).resolve().as_uri()],
                       check=True, capture_output=True, timeout=120)
    if not Path(png).exists():
        sys.exit(f"SVG를 그리지 못했습니다: {src}")


def to_jpeg(src, dst):
    if Path(src).suffix.lower() == ".svg":
        png = Path(dst).with_suffix(".svg.png")
        render_svg(src, png)
        try:
            return to_jpeg(png, dst)
        finally:
            png.unlink(missing_ok=True)
    try:
        img = ImageOps.exif_transpose(Image.open(src)).convert("RGB")  # 휴대폰 사진 회전 정보 반영
    except Exception as e:
        sys.exit(f"사진을 열 수 없습니다: {src}\n({e})\nHEIC 같은 형식이면 jpg로 저장해서 올려 주세요.")
    ratio = clamp_ratio(*img.size)
    if abs(ratio - img.width / img.height) > 0.001:
        img = ImageOps.fit(img, (round(img.height * ratio), img.height) if ratio < img.width / img.height
                           else (img.width, round(img.width / ratio)))  # 너무 넓으면 좌우, 너무 길면 위아래를 자름
    if img.width > MAX_W:
        img = img.resize((MAX_W, round(img.height * MAX_W / img.width)), Image.LANCZOS)
    img.save(dst, "JPEG", quality=92)  # 인스타 API는 JPEG만 받음


def convert_all(images, out):
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, src in enumerate(images, 1):
        dst = out / f"{i:02d}.jpg"
        to_jpeg(src, dst)
        paths.append(dst)
    return paths


def is_due(last, today):
    return last is None or (today - dt.date.fromisoformat(last)).days >= EVERY_DAYS


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()


def push(paths, msg):
    git("config", "user.name", "github-actions[bot]")
    git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    git("add", *map(str, paths))
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode:  # 실패 후 재시도면 같은 파일이 이미 저장돼 있음
        git("commit", "-m", msg)
    git("pull", "--rebase")  # 실행 중에 사진 폴더가 새로 올라왔어도 충돌 없이
    git("push")
    return git("rev-parse", "HEAD")


def api(method, path, **params):
    params["access_token"] = os.environ["IG_TOKEN"]
    r = requests.request(method, f"{API}/{path}", params=params if method == "GET" else None,
                         data=params if method == "POST" else None, timeout=60)
    if not r.ok:
        sys.exit(f"Instagram API 오류 {r.status_code} ({method} {path}): {r.text}")
    return r.json()


def publish(urls, caption):
    uid = os.environ["IG_USER_ID"]
    if len(urls) == 1:
        cid = api("POST", f"{uid}/media", image_url=urls[0], caption=caption)["id"]
    else:
        kids = [api("POST", f"{uid}/media", image_url=u, is_carousel_item="true")["id"] for u in urls]
        cid = api("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(kids), caption=caption)["id"]
    for _ in range(30):  # 인스타가 이미지를 다 가져갈 때까지 대기
        status = api("GET", cid, fields="status_code")["status_code"]
        if status == "FINISHED":
            return api("POST", f"{uid}/media_publish", creation_id=cid)["id"]
        if status == "ERROR":
            sys.exit("인스타가 이미지를 처리하지 못했습니다 (status ERROR).")
        time.sleep(5)
    sys.exit("인스타 처리 대기 시간 초과")


def main():
    state = json.loads(STATE.read_text("utf-8")) if STATE.exists() else {"last_posted": None, "posted": []}
    name = os.environ.get("FOLDER", "").strip()
    folder = next_post(state, name or None)
    if "--preview" in sys.argv:
        if not folder:
            sys.exit("올릴 폴더가 없습니다.")
        images, caption = read_post(folder)
        print(*convert_all(images, Path("preview")), sep="\n")
        print(f"캡션: {caption!r}")
        return

    today = dt.datetime.now(KST).date()
    if not name and not is_due(state["last_posted"], today) and os.environ.get("FORCE") != "true":
        print(f"오늘은 이미 올렸습니다 (마지막 게시: {state['last_posted']})")
        return
    if not folder:
        print("'올릴것' 폴더에 아직 안 올린 게시물이 없습니다.")
        return

    images, caption = read_post(folder)
    paths = convert_all(images, Path("cards") / today.isoformat())
    sha = push(paths, f"게시 이미지 {today}: {folder.name}")
    repo = os.environ["GITHUB_REPOSITORY"]
    urls = [f"https://raw.githubusercontent.com/{repo}/{sha}/{quote(p.as_posix())}" for p in paths]
    media_id = publish(urls, caption)
    print(f"게시 완료: {folder.name} (media id {media_id})")

    state["last_posted"] = today.isoformat()
    state["posted"].append(folder.name)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), "utf-8")
    push([STATE], f"게시 기록 {today}")


if __name__ == "__main__":
    main()
