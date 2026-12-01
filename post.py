"""구글 시트의 다음 글 한 줄을 카드뉴스 이미지로 만들어 인스타그램에 캐러셀로 올린다.

시트 열: 제목 | 카드1 ... | 이미지1 ... | 캡션   (한 줄 = 게시물 하나, 위에서부터 순서대로 올림)
  카드/이미지 열은 시트에 놓인 순서대로 한 장씩 들어감. 이미지 칸에는 이미지 주소(드라이브 공유 링크 가능)를 적음.
사용: python post.py                 # 오늘 아직 안 올렸으면 올림
      python post.py --render-only   # 이미지만 만들어 보기 (업로드 안 함)
"""
import csv, datetime as dt, io, json, os, re, subprocess, sys, time
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

EVERY_DAYS = 1  # 며칠마다 올릴지 (1 = 매일)
KST = dt.timezone(dt.timedelta(hours=9))
W, H, PAD = 1080, 1350, 90
BG, FG, ACCENT = "#111827", "#F9FAFB", "#FBBF24"
FONTS = [os.environ.get("FONT_PATH", ""),
         "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",  # GitHub Actions (fonts-noto-cjk)
         "C:/Windows/Fonts/malgunbd.ttf"]                         # 내 PC
API = "https://graph.facebook.com/v27.0"  # 페이스북 페이지 연동 방식 (페이지 토큰은 만료 없음)
STATE = Path("state.json")


def font(size):
    for p in FONTS:
        if p and Path(p).exists():
            return ImageFont.truetype(p, size, index=1 if p.endswith(".ttc") else 0)  # ttc 1번 = 한국어
    sys.exit("한글 폰트를 못 찾았습니다. FONT_PATH 환경변수에 폰트 경로를 넣어 주세요.")


def wrap(draw, text, f, width):
    lines = []
    for para in text.strip().split("\n"):
        line = ""
        for word in para.split(" "):
            cand = f"{line} {word}".strip()
            if draw.textlength(cand, font=f) <= width:
                line = cand
                continue
            if line:
                lines.append(line)
            line = ""
            for ch in word:  # 한 줄보다 긴 단어는 글자 단위로 자름
                if draw.textlength(line + ch, font=f) > width:
                    lines.append(line)
                    line = ""
                line += ch
        lines.append(line)
    return lines


def render(text, path, size, footer, cover=False):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    while True:  # 글이 길면 칸에 맞을 때까지 글씨를 줄임
        f = font(size)
        lines = wrap(d, text, f, W - 2 * PAD)
        lh = int(size * 1.45)
        if lh * len(lines) <= H - 2 * PAD - 120 or size <= 28:
            break
        size -= 4
    y = (H - lh * len(lines)) // 2
    if cover:
        d.rectangle([PAD, y - 60, PAD + 120, y - 44], fill=ACCENT)
    for ln in lines:
        d.text((PAD, y), ln, font=f, fill=FG)
        y += lh
    d.text((PAD, H - PAD), footer, font=font(32), fill=ACCENT, anchor="ls")
    img.save(path, "JPEG", quality=92)  # 인스타 API는 JPEG만 받음


def drive_direct(url):
    # 드라이브 공유 링크(file/d/ID/view, open?id=ID)를 실제 파일 주소로 바꿈
    m = re.search(r"drive\.google\.com/(?:file/d/|open\?id=|uc\?(?:.*&)?id=)([\w-]+)", url)
    return f"https://drive.google.com/uc?export=download&id={m.group(1)}" if m else url


def render_image(url, path, footer):
    try:
        r = requests.get(drive_direct(url), timeout=60)
        r.raise_for_status()
        photo = Image.open(io.BytesIO(r.content)).convert("RGB")
    except Exception as e:  # 사진 없이 올라가면 안 되므로 게시 전체를 멈춤
        sys.exit(f"이미지를 가져오지 못했습니다: {url}\n({e})\n드라이브라면 '링크가 있는 모든 사용자'로 공유했는지 확인하세요.")
    photo = ImageOps.contain(photo, (W, H - 2 * PAD))  # 잘리지 않게 비율 유지
    img = Image.new("RGB", (W, H), BG)
    img.paste(photo, ((W - photo.width) // 2, PAD // 2 + (H - 2 * PAD - photo.height) // 2))
    ImageDraw.Draw(img).text((PAD, H - PAD), footer, font=font(32), fill=ACCENT, anchor="ls")
    img.save(path, "JPEG", quality=92)


def load_rows(src):
    text = requests.get(src, timeout=30).content.decode("utf-8-sig") if src.startswith("http") \
        else Path(src).read_text("utf-8-sig")
    rows = []
    for r in csv.DictReader(io.StringIO(text)):
        title = (r.get("제목") or "").strip()
        if title:
            slides = [("image" if k.startswith("이미지") else "text", v.strip())
                      for k, v in r.items() if k and k.startswith(("카드", "이미지")) and v and v.strip()]
            rows.append({"title": title, "slides": slides[:9], "caption": (r.get("캡션") or "").strip()})
    return rows


def make_cards(row, folder):
    folder.mkdir(parents=True, exist_ok=True)
    slides = [("text", row["title"])] + row["slides"]
    paths = []
    for i, (kind, value) in enumerate(slides, 1):
        p = folder / f"{i:02d}.jpg"
        footer = f"{i} / {len(slides)}"
        if kind == "image":
            render_image(value, p, footer)
        else:
            render(value, p, 84 if i == 1 else 56, footer, cover=i == 1)
        paths.append(p)
    return paths


def is_due(last, today):
    return last is None or (today - dt.date.fromisoformat(last)).days >= EVERY_DAYS


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()


def push(paths, msg):
    git("config", "user.name", "github-actions[bot]")
    git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    git("add", *map(str, paths))
    git("commit", "-m", msg)
    git("push")
    return git("rev-parse", "HEAD")


def api(method, path, **params):
    params["access_token"] = os.environ["IG_TOKEN"]
    r = requests.request(method, f"{API}/{path}", params=params if method == "GET" else None,
                         data=params if method == "POST" else None, timeout=60)
    if not r.ok:
        sys.exit(f"Instagram API 오류 {r.status_code}: {r.text}")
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
    src = os.environ.get("SHEET_CSV_URL") or "sample.csv"
    if "--render-only" in sys.argv:
        rows = load_rows(src)
        for i, row in enumerate(rows, 1):
            print(*make_cards(row, Path("preview") / f"{i:02d}"), sep="\n")
        return

    state = json.loads(STATE.read_text("utf-8")) if STATE.exists() else {"last_posted": None, "posted": []}
    today = dt.datetime.now(KST).date()
    if not is_due(state["last_posted"], today) and os.environ.get("FORCE") != "true":
        print(f"아직 {EVERY_DAYS}일이 안 지남 (마지막 게시: {state['last_posted']})")
        return
    row = next((r for r in load_rows(src) if r["title"] not in state["posted"]), None)
    if not row:
        print("시트에 아직 안 올린 글이 없습니다.")
        return

    paths = make_cards(row, Path("cards") / today.isoformat())
    sha = push(paths, f"카드 이미지 {today}: {row['title']}")
    repo = os.environ["GITHUB_REPOSITORY"]
    urls = [f"https://raw.githubusercontent.com/{repo}/{sha}/{p.as_posix()}" for p in paths]
    media_id = publish(urls, row["caption"])
    print(f"게시 완료: {row['title']} (media id {media_id})")

    state["last_posted"] = today.isoformat()
    state["posted"].append(row["title"])
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), "utf-8")
    push([STATE], f"게시 기록 {today}")


if __name__ == "__main__":
    main()
