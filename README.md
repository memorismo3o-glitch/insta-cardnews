# 인스타 자동 업로드

`올릴것` 폴더에 올려 둔 사진을 **매일 오전 10시**에 하나씩 인스타그램에 캐러셀로 올립니다.
GitHub Actions에서 무료로 돌아갑니다.

## 게시물 올리는 법 (매번 하는 일)
1. 바탕화면에서 게시물 하나당 폴더를 하나 만듭니다.
   ```
   01_대구가을여행/
      1.jpg  2.jpg  3.jpg    ← 파일 이름 순서대로 들어감 (최대 10장)
      캡션.txt               ← 캡션 내용 (메모장으로 작성, 없어도 됨)
   ```
   - 폴더 이름 앞에 `01_`, `02_` 처럼 번호를 붙이면 그 순서대로 올라갑니다.
   - 사진은 jpg/png/webp. 아이폰 HEIC는 jpg로 바꿔서 넣어 주세요.
   - 너무 길거나 넓은 사진은 인스타 앱처럼 가운데 기준으로 살짝 잘립니다 (허용 비율 4:5 ~ 1.91:1).
2. GitHub 저장소 → `올릴것` 폴더로 들어가기 → **Add file → Upload files**
3. 바탕화면의 게시물 폴더를 **통째로 끌어다 놓기** → 아래 **Commit changes** 클릭.

끝입니다. 다음 날 오전 10시부터 폴더 이름 순서대로 하루에 하나씩 올라갑니다.
올린 폴더 이름은 `state.json`에 기록되어 다시 올라가지 않습니다.

> 저장소가 Public이라 올린 사진은 GitHub에서 누구나 볼 수 있습니다. (인스타가 공개 주소에서 사진을 가져가야 해서 필요)

## 처음 한 번만 하는 설정 (이미 완료)
- 인스타 비즈니스/크리에이터 계정 + 페이스북 페이지 연결
- GitHub 저장소 Secrets: `IG_TOKEN`(페이지 토큰, 만료 없음), `IG_USER_ID`(instagram_business_account id)
  - 토큰 받는 법: developers.facebook.com 앱 → Graph API 탐색기에서 `instagram_basic`, `instagram_content_publish`,
    `pages_show_list`, `pages_read_engagement`, `business_management` 권한으로 토큰 생성 → 액세스 토큰 디버거에서 연장
    → 탐색기에서 `me/accounts?fields=name,access_token,instagram_business_account` 실행

## 지금 바로 올리기
저장소 → Actions → "카드뉴스 자동 업로드" → **Run workflow** → `force` 체크 → 실행.
특정 폴더를 바로 올리려면 `folder` 칸에 폴더 이름을 적고 실행 (앱의 "인스타 보내기"가 이 방식으로 부름).

## 바꾸고 싶을 때
- 며칠마다: `post.py`의 `EVERY_DAYS` (1 = 매일)
- 몇 시에: `.github/workflows/post.yml`의 `cron` (한국 시간 − 9시간. 오전 10시 = `"0 1 * * *"`)
- 멈추기: Actions → 워크플로 → `...` → Disable workflow

## 내 PC에서 미리보기
```
pip install -r requirements.txt
python post.py --preview     # 다음에 올라갈 폴더의 사진을 preview/ 에 변환해 봄
```

## 알아둘 점
- GitHub 예약 실행은 몇 분~수십 분 늦게 시작될 수 있습니다.
- 사진을 못 열거나 10장이 넘으면 그날 게시는 멈추고 GitHub가 실패 메일을 보냅니다. 폴더를 고치면 다음 날 다시 시도합니다.
- 다시 올리고 싶은 폴더는 `state.json`의 `posted`에서 이름을 지우세요.
