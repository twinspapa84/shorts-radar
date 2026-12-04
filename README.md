# 📡 트윈스파파 소재 레이더 (shorts-radar)

40대 유부남·아빠·직장인 썰툰 쇼츠용 **오늘의 소재 후보**를 매일 아침 모아 주는 0원 웹앱입니다.

- 웹앱(현재 운영 주소): <https://twinspapa84.github.io/shorts-maker/radar/>
- 본체 저장소: <https://github.com/twinspapa84/shorts-radar>
- 수집 주기: 매일 **KST 07:30** (Pickle 예약 작업이 실행·커밋. GitHub Actions 워크플로 원본은 `workflow_templates/daily_radar.yml`)
- 서버·유료 API 없음. GitHub Actions + GitHub Pages 만 사용합니다.

## 쓰는 법 (아이폰)

1. 매일 아침 사이트를 연다.
2. 마음에 드는 카드에서 **📋 클로드 검토·대본 프롬프트 복사**를 누른다.
3. 클로드 앱에 붙여넣는다 → *검토 + 6컷 대본 + 웹툰 그림 프롬프트 + 스튜디오 JSON* 이 한 번에 나온다.
4. JSON을 [shorts-maker 스튜디오](https://twinspapa84.github.io/shorts-maker/)의 **📋 JSON 한 번에 채우기**에 붙여넣고 렌더한다.

바로 새 소재를 받고 싶으면 사이트 상단 **↻ 지금 새로고침** → **Run workflow** → 1~2분 뒤 사이트 새로고침.

## 무엇을 모으나

공개 피드/공개 페이지만 읽습니다. 소스 하나가 막히거나 형식이 바뀌면 그 소스만 건너뛰고 나머지로 계속합니다.

| 소스 | 방식 |
|---|---|
| 네이트판 톡커들의 선택 · 인기글 | 랭킹 HTML |
| 네이트판 결혼·시집·친정 / 남편 VS 아내 / 회사생활 / 사는얘기 / 40대 이야기 | 게시판 베스트 HTML |
| 82cook 자유게시판 (속풀이방) | 목록 HTML |
| 뽐뿌 자유게시판 · 유머게시판 | RSS |
| 클리앙 모두의공원 | 목록 HTML |
| 보배드림 베스트 · 유머·이슈 | 목록 HTML |
| 디시인사이드 실시간 베스트 | 목록 HTML |
| 구글 뉴스 (부부·육아·직장·용돈·사연 검색) | RSS |
| 구글 트렌드 한국 (실시간 인기 검색어 + 뉴스) | RSS |

하루 **25~30건**을 저장합니다. 점수 = 장르 키워드 가중치(부부·가족 / 직장·사회 / 소비·일상) + 게시판 성격 보정 + 썰 신호(사연·하소연·황당 등) + 댓글·조회 + 최신성. 정치·사건사고·연예·스포츠·부동산·증시·기사체 글은 걸러내고, 같은 이야기가 여러 게시판에 올라온 경우 하나만 남깁니다.

## 결과 파일

`docs/data/radar.json`

```json
{
  "generated_at": "2026-12-01T18:12:00+09:00",
  "generated_label": "2026-12-01 18:12 KST",
  "count": 28,
  "categories": {"부부·가족": 14, "직장·사회": 9, "소비·일상": 5},
  "sources": [{"name": "네이트판 톡커들의 선택", "ok": true, "collected": 14}],
  "items": [
    {
      "id": "a1b2c3d4e5",
      "title": "원문 제목",
      "source": "뽐뿌 자유게시판",
      "url": "https://원문링크",
      "summary": "본문 첫 부분 요약",
      "why": "회식 키워드 · 댓글 500",
      "category": "직장·사회",
      "tags": ["직장 생존기"],
      "comments": 500,
      "views": 0,
      "published": "2026-12-01 09:05",
      "score": 41.7
    }
  ]
}
```

## 로컬 실행

```bash
python3 scripts/fetch_radar.py   # 표준 라이브러리만 사용, 결과는 docs/data/radar.json
```

## 구조

```
.github/workflows/daily_radar.yml   매일 07:30 수집·커밋
scripts/fetch_radar.py              수집·점수화·선별
docs/index.html                     모바일 웹앱 (GitHub Pages)
docs/data/radar.json                결과 데이터
```

## 프롬프트에 담긴 채널 공식

- 제목에서 결말 스포일러 금지
- 40대 안경 쓴 유부남 아빠 1인칭 톤, 첫 컷은 사건·대사로
- 마지막 컷 1초 반전 + 댓글 유도 질문
- 6컷 고정, 컷당 나레이션 15~32자
- 그림은 한국 웹툰풍 · 말풍선 없음 · 가로 3:2
- 스튜디오 JSON: `template: "community"`, `board_name: "트윈스파파"`, `speed: 1.35`

> 공개 저장소입니다. 개인정보·회사명·실제 종목/학원명은 넣지 않습니다.
