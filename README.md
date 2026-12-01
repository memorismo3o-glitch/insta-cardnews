# 인스타 카드뉴스 자동 업로드

구글 시트에 적어 둔 글을 **매일 오전 10시**에 카드뉴스(캐러셀)로 만들어 인스타그램에 자동으로 올립니다.
GitHub Actions에서 무료로 돌아갑니다.

## 동작 방식
매일 10:00(KST)에 실행 → 오늘 이미 올렸으면 그냥 종료
→ 아니면 시트에서 **아직 안 올린 첫 번째 줄**을 골라 → 카드 이미지 생성 → 인스타에 게시 → `state.json`에 기록

## 1. 구글 시트 만들기
1. 첫 줄(머리글)을 정확히 `제목 | 카드1 | 카드2 | ... | 카드9 | 캡션` 으로 만듭니다. 형식은 `sample.csv`를 보세요.
   - 한 줄 = 게시물 하나입니다. 1장은 제목 표지, 그다음은 카드1, 카드2… 순서이고 빈 칸은 건너뜁니다.
   - **제목은 겹치면 안 됩니다.** 올렸는지 여부를 제목으로 구분합니다.
   - **사진 넣기:** `이미지1`, `이미지2` … 열을 만들고 이미지 **주소**를 적습니다. 시트에 사진을 직접 붙여 넣으면 안 들어갑니다.
     - 구글 드라이브 사진: 공유 → "링크가 있는 모든 사용자" → 링크 복사해서 그대로 붙여 넣기
     - 카드/이미지 열은 시트에 놓인 왼쪽→오른쪽 순서대로 들어갑니다. (예: 카드1 | 이미지1 | 카드2 → 글, 사진, 글)
     - 표지 포함 최대 10장. 이미지를 못 가져오면 그날 게시는 멈추고 GitHub가 실패 메일을 보냅니다.
2. 파일 → 공유 → **웹에 게시** → 해당 시트 → **쉼표로 구분된 값(.csv)** → 게시 → 나온 링크를 복사합니다.

## 2. 인스타 / 페이스북 / Meta 준비 (페이스북 페이지 연동 방식)
1. 인스타를 **비즈니스** 또는 **크리에이터** 계정으로 전환합니다 (공개 계정).
2. 페이스북에서 **페이지**를 만들고, 페이지 설정 → 연결된 계정 → **Instagram 연결**.
3. developers.facebook.com 앱 → 이용 사례 → Instagram API → **Facebook 로그인이 포함된 API 설정**에서 권한
   `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`, `business_management` 추가.
4. [Graph API 탐색기](https://developers.facebook.com/tools/explorer)에서 내 앱 선택 → 위 권한 체크 → **Generate Access Token**.
5. [액세스 토큰 디버거](https://developers.facebook.com/tools/debug/accesstoken)에 그 토큰을 넣고 → 맨 아래 **액세스 토큰 연장** → 장기 토큰 복사.
6. 탐색기에 장기 토큰을 붙여 넣고 `me/accounts?fields=name,access_token,instagram_business_account` 실행.
   - 내 페이지의 `access_token` → `IG_TOKEN` (장기 토큰으로 받은 페이지 토큰은 **만료 없음**)
   - `instagram_business_account.id` → `IG_USER_ID`
   - 디버거에 이 페이지 토큰을 넣어 만료가 "안 함(Never)"인지 확인하세요.
   - 내 계정에만 올리는 용도라 앱 심사(App Review)는 필요 없습니다.

## 3. GitHub 저장소 만들기
1. GitHub에서 **Public** 저장소를 만들고 이 폴더를 올립니다.
   (인스타가 이미지를 `raw.githubusercontent.com` 공개 주소에서 가져가기 때문에 Public이어야 합니다.)
2. 저장소 → Settings → Secrets and variables → Actions → **New repository secret**으로 3개를 등록합니다.

| 이름 | 값 |
|---|---|
| `SHEET_CSV_URL` | 1단계에서 복사한 CSV 링크 |
| `IG_TOKEN` | 2단계 페이지 토큰 |
| `IG_USER_ID` | 2단계 instagram_business_account id |

## 4. 첫 실행
저장소 → Actions → "카드뉴스 자동 업로드" → **Run workflow** → `force` 체크 → 실행.
성공하면 인스타에 바로 올라가고, 그 뒤로는 매일 자동으로 올라갑니다.

## 내 PC에서 미리보기
```
pip install -r requirements.txt
python post.py --render-only          # sample.csv → preview/ 폴더에 이미지 생성
```
실제 시트로 보려면 `$env:SHEET_CSV_URL="CSV링크"` 를 먼저 설정하세요. 디자인(색, 글씨 크기)은 `post.py` 맨 위 상수에서 바꿉니다.

## 알아둘 점
- GitHub의 예약 실행은 몇 분~수십 분 늦게 시작될 수 있습니다 (10:00 정각 보장 안 됨).
- 실패하면 GitHub가 메일로 알려 줍니다. 게시가 실패하면 기록이 안 남아서 다음 날 다시 시도합니다.
- 카드는 표지 포함 최대 10장입니다 (인스타 캐러셀 한도).
- 올린 글을 다시 올리고 싶으면 `state.json`의 `posted`에서 그 제목을 지우세요.
