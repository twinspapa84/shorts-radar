#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
트윈스파파 소재 레이더 — 매일 한국 공개 커뮤니티/뉴스에서 '40대 유부남 썰툰' 소재 후보를 모은다.

원칙: 기사·사건·정치·연예는 걷어내고, 1인칭으로 터지는 웃기고 공감되는 썰
      (부부·육아·직장·소비 반전담)에만 높은 점수를 준다.

- 표준 라이브러리만 사용 (GitHub Actions 러너에서 추가 설치 없이 동작)
- 소스 하나가 막히거나 형식이 바뀌어도 나머지로 계속 진행한다
- 결과: docs/data/radar.json (하루 25~30건)
"""
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
TIMEOUT = 20
OUT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "docs", "data", "radar.json")
MAX_ITEMS = 30          # 저장 상한
TARGET_MIN = 25         # 이 밑으로 떨어지면 제한을 풀어서라도 채운다

# ── 장르 키워드: 카테고리별 (단어, 가중치) ─────────────────────────────
KEYWORDS = {
    "부부·가족": [
        ("아내", 6), ("와이프", 6), ("마누라", 6), ("남편", 6), ("부부", 6), ("신혼", 5),
        ("결혼", 4), ("이혼", 3), ("처가", 5), ("시댁", 6), ("장모", 6), ("장인", 5),
        ("아들", 5), ("딸", 5), ("아이", 4), ("육아", 6), ("초등", 4), ("학부모", 5),
        ("아빠", 5), ("엄마", 4), ("가족", 3), ("명절", 6), ("아내한테", 6),
        ("애들", 3), ("아이들", 4), ("집사람", 6), ("부인", 4), ("처남", 5), ("처형", 4),
        ("며느리", 5), ("사위", 4), ("시어머니", 6), ("장인어른", 5), ("조카", 4),
        ("결혼식", 4), ("축의금", 5), ("제사", 5), ("가사", 3), ("설거지", 4), ("빨래", 3),
        ("학원", 3), ("숙제", 3), ("맞벌이", 6), ("전업주부", 6), ("신혼집", 5),
        ("부모님", 3), ("장모님", 6), ("애한테", 4), ("아들놈", 4), ("딸내미", 4),
        ("시누이", 6), ("올케", 5), ("친정", 5), ("시아버지", 6), ("아내가", 6),
        ("남편이", 6), ("애엄마", 5), ("아이방", 4), ("출산", 4), ("유치원", 4),
        ("어린이집", 4), ("병원비", 4), ("등원", 4), ("하원", 4), ("퇴근길", 4),
    ],
    "직장·사회": [
        ("회사", 5), ("직장", 6), ("상사", 6), ("부장", 5), ("과장", 4), ("팀장", 5),
        ("사장", 4), ("동료", 4), ("후배", 4), ("선배", 4), ("야근", 5), ("회식", 5),
        ("퇴사", 5), ("월급", 5), ("연봉", 5), ("승진", 4), ("알바", 4), ("손님", 4),
        ("민원", 4), ("출근", 4), ("거래처", 4), ("면접", 4), ("진상", 6), ("클레임", 5),
        ("사무실", 4), ("점장", 4), ("연차", 4), ("휴가", 3), ("퇴근", 4), ("결재", 4),
        ("업무", 3), ("보고서", 3), ("계약서", 3), ("사원", 3), ("대리", 3), ("인턴", 4),
        ("직원", 4), ("사장님", 4), ("고객", 4), ("회사생활", 6), ("동기", 4),
        ("팀원", 4), ("월요일", 4), ("출장", 4), ("워라밸", 5), ("성과급", 5),
    ],
    "소비·일상": [
        ("용돈", 6), ("비상금", 6), ("카드값", 6), ("적금", 4), ("대출", 4), ("지출", 4),
        ("가격", 3), ("할인", 3), ("마트", 3), ("편의점", 3), ("중고", 4), ("당근", 3),
        ("리뷰", 3), ("환불", 4), ("장바구니", 3), ("관리비", 4), ("지름", 3), ("사기당", 3),
        ("장보기", 3), ("코스트코", 3), ("다이소", 3), ("쿠팡", 2), ("배송", 3), ("교환", 3),
        ("구독", 3), ("요금", 3), ("전기요금", 4), ("보험료", 4), ("주차비", 4), ("세차", 3),
        ("기름값", 4), ("외식", 3), ("배달비", 4), ("통신비", 4), ("택배", 3), ("배달", 3),
        ("생활비", 6), ("공과금", 4), ("월급날", 5), ("가계부", 5), ("폰비", 4),
    ],
}

# ── 걸러낼 것: 사건·정치·연예·증시·기사체 ────────────────────────────
BLOCK_HEAVY = [
    "사망", "숨져", "숨진", "시신", "살인", "피살", "변사", "교통사고", "화재", "지진",
    "태풍", "홍수", "실종", "부상", "중상", "참사", "전쟁", "테러", "마약", "성폭행",
    "성추행", "학대", "가정폭력", "자살", "극단적", "투신", "시위", "집회", "파업",
    "구속", "체포", "기소", "재판", "선고", "징역", "벌금", "고소", "소송", "횡령",
    "배임", "논란", "의혹", "규탄", "성명서", "청원", "폭행", "죽음", "응급실",
    "중태", "사고사", "익사", "추락", "붕괴", "폭발", "부부관계", "성관계", "유언장",
    "떠난 아빠", "장례", "빈소", "사형", "흉기", "칼부림", "납치", "감금", "폭로",
    "고발", "진정서", "시한", "사체", "변사체", "실족", "투숙", "화상", "중환자",
    "불륜", "바람피", "외도", "상간", "성범죄", "오피", "싸패", "사이코패스", "나르", "나르시",
    "이혼소송", "양육권", "위자료", "가스라이팅",
]
BLOCK_POLITICS = [
    "대통령", "국회", "검찰", "탄핵", "선거", "여당", "야당", "정부", "장관", "의원",
    "정당", "국힘", "민주당", "총리", "청와대", "대선", "총선", "북한", "미사일",
    "여론조사", "특검", "공수처", "법안", "예산", "심의", "국정", "여야", "정책",
    "이재명", "윤석열", "한동훈", "이낙연", "문재인", "유시민", "최배근", "김어준",
    "진보", "보수", "좌파", "우파", "정치", "시녀", "변절", "국민의힘", "민주당",
    "한준호", "이준석", "조국", "김건희", "권성동", "정청래", "박찬대", "추경호",
    "당대표", "원내대표", "장차관", "청문회", "국감", "감사원", "특별법", "개헌",
    "개각", "출마", "공천", "지지율", "보수층", "진보층", "패널", "토론회", "규정",
    "위헌", "헌재", "법원", "판결", "판사", "검사", "경찰청", "피의자", "불구속",
    "공판", "영장", "구형", "선거법", "위원회", "위원장", "청사", "정부서울",
]
BLOCK_ENT = [
    "아이돌", "걸그룹", "보이그룹", "컴백", "앨범", "콘서트", "열애", "결별", "소속사",
    "시청률", "예능", "드라마", "배우", "가수", "연예인", "팬미팅", "데뷔", "복귀",
    "무대", "직캠", "팬덤", "멤버", "그룹", "라방", "아이브", "리센느", "카리나",
    "마운자로", "비만약", "다이어트약", "포미닛", "본캐부캐", "예고", "본방", "출연",
    "촬영", "감독", "제작발표회", "포토타임", "레드카펫", "시상식", "유튜버", "인플루언서",
]
BLOCK_MONEY = [
    "증시", "코스피", "코스닥", "환율", "금리", "부동산", "청약", "재건축", "집값",
    "수출", "수입", "달러", "한은", "한국은행", "잠정", "GDP", "경상수지", "무역수지",
    "물량", "지수", "통계청", "소비자물가", "주식", "투자", "코인", "수익률", "펀드",
    "비트코인", "주가", "공모주", "IPO", "증권", "회장", "재벌", "아파트값", "분양",
    "전세", "월세", "매매가", "시세", "공시지가", "양도세", "종부세",
]
BLOCK_MEDIA = [
    "특보", "속보", "단독", "종합", "브리핑", "인터뷰", "발표했다", "밝혔다", "밝혀져",
    "조사 결과", "전문가", "칼럼", "사설", "기자", "앵커", "통신", "알려졌다", "[단독]",
    "[속보]", "[영상]", "[포토]", "[그래픽]", "보도", "취재", "관계자", "정부는",
    "KBS", "MBC", "SBS", "JTBC", "YTN", "방송사", "방통위", "채널A", "TV조선",
]
BLOCK_TECH = [
    "코딩", "개발자", "서버", "아이폰", "갤럭시", "안드로이드", "ios", "업데이트",
    "와이파이", "공유기", "그래픽카드", "cpu", "gpu", "게임", "스팀", "콘솔", "렌더",
    "반도체", "엔비디아", "오픈ai", "챗gpt", "gpt", "클로드", "ai ", "모델",
    "제미나이", "인공지능", "램가격", "ddr", "ssd", "노트북", "스마트폰", "요금제",
]
BLOCK_VULGAR = [
    "팬티", "고추", "야스", "자위", "음란", "야동", "몰카", "성기", "섹스", "변태",
    "성매매", "조건만남", "원조교제",
]
BLOCK_SPORTS = [
    "야구", "축구", "배구", "KBO", "프로야구", "해축", "전국노래자랑", "목사",
]
BLOCK_COURT = [
    "무죄", "유죄", "죽은", "방치", "시체", "구속영장", "벌금형", "징계",
    "부정수급", "타낸", "가로챈", "사기 혐의",
]
BLOCK_ALL = (BLOCK_HEAVY + BLOCK_POLITICS + BLOCK_ENT + BLOCK_MONEY + BLOCK_MEDIA
             + BLOCK_TECH + BLOCK_VULGAR + BLOCK_SPORTS + BLOCK_COURT)
# 본문 요약은 점수를 매긴 뒤에 채워지므로, 그때 한 번 더 보는 목록
# (불륜·성·이혼소송 + 기존 성적 표현만 — 사건 단어까지 넣으면 멀쩡한 사연이 빠진다)
BLOCK_AFTER_SUMMARY = BLOCK_VULGAR + [
    "불륜", "바람피", "외도", "상간", "성범죄", "오피", "싸패", "사이코패스", "나르", "나르시",
    "이혼소송", "양육권", "위자료", "가스라이팅",
]

# ── 썰 신호 ─────────────────────────────────────────────────────────
SIGN_FIRST_PERSON = ["내가 ", "나는 ", "나도 ", "우리 ", "우리집", "저는 ", "제가 ",
                     "와이프가", "아내가", "남편이", "아들이", "딸이", "애가 ", "회사에서",
                     "상사가", "팀장이", "부장이", "형이 ", "누나가", "동생이"]
SIGN_SPEECH = ["했는데", "하더라", "더라", "잖아", "거든", "했음", "였음", "길래",
               "더니", "는데", "니까", "했다가", "했더니", "하려다", "했대", "래요"]
SIGN_REACTION = ["ㅋㅋ", "ㅎㅎ", "ㄷㄷ", "웃기", "웃겨", "웃김", "황당", "어이없", "기가 차",
                 "빡치", "빡침", "열받", "어처구니", "당황", "레전드", "실화"]
SIGN_TWIST = ["알고보니", "결국", "근데", "그런데", "반전", "그래서", "결말", "알고 보니"]
SIGN_ASK = ["조언", "어떻게", "어때", "맞나", "인가요", "할까요", "궁금", "고민"]
SIGN_DAD = ["와이프가", "와이프한테", "아내가", "아내한테", "마누라", "집사람", "애들이",
            "아들이", "아들놈", "딸이", "쌍둥이", "아빠가", "아빠한테", "우리 애"]

# 짧은 키워드가 다른 단어 안에서 잡히는 오탐 방지 (아이브·아이템 등)
MASK_WORDS = ["아이브", "아이유", "아이폰", "아이템", "아이돌", "아이콘", "아이스",
              "딸기", "아들래미", "애플", "애니메이션", "회사원", "가족여행",
              "아이러니", "아이디어", "아이디", "아이큐", "아이언"]
# 짧은 키워드가 더 긴 단어 안에서 잡히는 경우 (장인 ← 직장인·사장인)
KW_MASK = {
    "장인": ["직장인", "사장인", "회장인", "공장인", "환경인", "노장인", "대장인"],
    "아이": ["아이브", "아이유", "아이폰", "아이템", "아이돌", "아이콘", "아이스",
             "아이러니", "아이디어", "아이디", "아이큐", "아이언"],
    "딸": ["딸기"],
    "가족": ["가족여행"],
    "대리": ["대리점", "대리석", "대리운전"],
    "사장": ["사장님"],
}

# 썰 다운 글감임을 알려주는 신호
STORY_WORDS = [("썰", 5), ("사연", 5), ("실화", 4), ("어이없", 5), ("황당", 5),
               ("레전드", 4), ("웃기", 4), ("웃긴", 4), ("빡치", 3), ("기가", 3),
               ("고민", 3), ("하소연", 5), ("결혼지옥", 5), ("기싸움", 5), ("난처", 4),
               ("당황", 4), ("개빡", 4), ("빡침", 4), ("단톡", 3), ("조언", 4)]

# 1인칭 썰이 터지는 커뮤니티에 가산점 (기사보다 위)
SOURCE_BIAS = {
    "pann_life": 9.0, "pann_total": 7.0, "pann_marry": 2.0, "pann_couple": 2.0,
    "pann_work": 9.0, "pann_parenting": 6.0, "pann_40": 9.0,
    "ppomppu_free": 8.0, "ppomppu_humor": 7.0, "clien": 8.0, "bobae": 7.0,
    "bobae_humor": 7.0, "cook82": 3.0, "dcbest": 5.0,
    "gnews": -6.0, "trends": -12.0,
}
NEWS_SOURCES = {"gnews", "trends"}

# 게시판 성격 보정: 제목에 우리 키워드가 없어도 그 게시판 글이면 장르를 믿는다
SOURCE_CATEGORY = {
    "pann_work": "직장·사회",
    "pann_marry": "부부·가족",
    "pann_couple": "부부·가족",
    "pann_parenting": "부부·가족",
    "cook82": "부부·가족",
}

ANGLE_TAGS = [
    (["아내", "와이프", "마누라", "아내한테", "집사람"], "아내와의 기싸움"),
    (["남편"], "남편 잔소리"),
    (["용돈", "비상금", "카드값"], "용돈·비상금 봉변"),
    (["육아", "아들", "딸", "아이", "애들", "초등", "학부모", "유치원", "어린이집"], "육아 현실"),
    (["회사", "직장", "상사", "부장", "팀장", "회식", "야근"], "직장 생존기"),
    (["퇴사", "연봉", "이직", "승진"], "퇴사·연봉 각"),
    (["명절", "시댁", "처가", "장모", "시어머니", "시누이"], "명절·가족 모임"),
    (["중고", "당근", "환불", "리뷰"], "중고거래·소비"),
    (["배달", "택배", "편의점", "마트", "장보기"], "생활 밀착"),
    (["결혼지옥", "하소연", "고민"], "부부 갈등 사연"),
    (["학원", "숙제", "학부모"], "학부모 라이프"),
    (["이혼", "별거", "친정", "외박"], "부부 위기 사연"),
]


def log(msg):
    print(msg, flush=True)


def http_get(url, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ko-KR,ko;q=0.9",
        "Referer": "https://www.google.com/",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    for enc in ("utf-8", "euc-kr", "cp949"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "ignore")


def strip_tags(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def to_int(s):
    if not s:
        return 0
    s = re.sub(r"[^0-9.]", "", s)
    if not s:
        return 0
    try:
        return int(float(s))
    except ValueError:
        return 0


def parse_rss(xml_text):
    """RSS/Atom을 느슨하게 파싱해 dict 목록으로 만든다."""
    out = []
    try:
        root = ET.fromstring(xml_text.encode("utf-8") if isinstance(xml_text, str) else xml_text)
    except ET.ParseError:
        for block in re.findall(r"<item>(.*?)</item>", xml_text, re.S):
            def pick(tag):
                m = re.search(r"<%s[^>]*>(.*?)</%s>" % (tag, tag), block, re.S)
                return html.unescape(strip_tags(m.group(1))) if m else ""
            out.append({
                "title": pick("title"), "link": pick("link"), "desc": pick("description"),
                "date": pick("pubDate"), "hits": pick("hits"),
            })
        return out

    for item in root.iter():
        if item.tag.split("}")[-1] not in ("item", "entry"):
            continue
        d = {"title": "", "link": "", "desc": "", "date": "", "hits": "", "news": []}
        for child in item:
            tag = child.tag.split("}")[-1]
            text = (child.text or "").strip()
            if tag == "title":
                d["title"] = html.unescape(text)
            elif tag == "link":
                d["link"] = text or child.attrib.get("href", "")
            elif tag in ("description", "summary", "content"):
                d["desc"] = strip_tags(html.unescape(text))
            elif tag in ("pubDate", "published", "updated"):
                d["date"] = text
            elif tag == "hits":
                d["hits"] = text
            elif tag == "approx_traffic":
                d["traffic"] = text
            elif tag == "news_item":
                ni = {}
                for c in child:
                    ni[c.tag.split("}")[-1]] = html.unescape((c.text or "").strip())
                if ni.get("news_item_title"):
                    d["news"].append(ni)
        if d["title"]:
            out.append(d)
    return out


def parse_kst(raw, fallback_days=1):
    """RSS 날짜 문자열 → KST datetime. 실패하면 None."""
    if not raw:
        return None
    from email.utils import parsedate_to_datetime
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(KST)
    except Exception:
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%SZ",
                "%Y-%m-%d %H:%M", "%Y.%m.%d %H:%M"):
        try:
            dt = datetime.strptime(raw, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=KST)
            return dt.astimezone(KST)
        except Exception:
            continue
    return None


# ── 소스: 뽐뿌 자유/유머 (RSS) ─────────────────────────────
def fetch_ppomppu(board_id, label):
    url = "https://www.ppomppu.co.kr/rss.php?id=%s" % board_id
    items = parse_rss(http_get(url))
    out = []
    for it in items[:40]:
        m = re.search(r"\[(\d+)\|(\d+)\|(\d+)\|(\d+)\]", it.get("hits", ""))
        reactions = int(m.group(2)) if m else 0
        out.append({
            "title": it["title"],
            "url": it["link"].replace("http://", "https://"),
            "summary": it["desc"][:160],
            "published": parse_kst(it.get("date", "")),
            "comments": reactions,
            "views": 0,
        })
    return label, out


def fetch_ppomppu_free():
    return fetch_ppomppu("freeboard", "뽐뿌 자유게시판")


def fetch_ppomppu_humor():
    return fetch_ppomppu("humor", "뽐뿌 유머게시판")


# ── 소스: 클리앙 모두의공원 (HTML) ─────────────────────────
def fetch_clien():
    out = []
    blocks = []
    for p in (1, 2, 3):
        try:
            page = http_get("https://www.clien.net/service/board/park?&po=%d" % p)
        except Exception:
            continue
        blocks += re.split(r'<div class="list_item symph_row', page)[1:]
        time.sleep(0.3)
    for block in blocks:
        m = re.search(r'<a class="list_subject"\s+href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
        if not m:
            continue
        href = m.group(1)
        title = strip_tags(m.group(2))
        cmt = re.search(r'data-comment-count="?(\d+)', block)
        hit = re.search(r'<span class="hit">([\d.]+)\s*([kKmM]?)</span>', block)
        views = 0
        if hit:
            mult = {"": 1, "k": 1000, "K": 1000, "m": 1000000, "M": 1000000}[hit.group(2)]
            views = int(float(hit.group(1)) * mult)
        date = re.search(r'<span class="timestamp">([\d\-: ]+)</span>', block)
        if href.startswith("/"):
            href = "https://www.clien.net" + href
        out.append({
            "title": title,
            "url": href,
            "summary": "",
            "published": parse_kst((date.group(1).strip() + " +0900") if date else ""),
            "comments": int(cmt.group(1)) if cmt else 0,
            "views": views,
        })
    return "클리앙 모두의공원", out


# ── 소스: 보배드림 베스트 / 유머·이슈 (HTML) ─────────────────────────
def fetch_bobae_board(code, label):
    out = []
    blocks = []
    for p in (1, 2):
        try:
            page = http_get("https://www.bobaedream.co.kr/list?code=%s&page=%d" % (code, p))
        except Exception:
            continue
        blocks += re.split(r"<tr[^>]*itemscope", page)[1:]
        time.sleep(0.3)
    for block in blocks:
        m = re.search(r'<a class="bsubject"[^>]*href="([^"]+)"[^>]*title="([^"]*)"', block)
        if not m:
            m2 = re.search(r'<a class="bsubject"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
            if not m2:
                continue
            href, title = m2.group(1), strip_tags(m2.group(2))
        else:
            href, title = m.group(1), html.unescape(m.group(2))
        if not title:
            continue
        cmt = re.search(r'totreply">(\d+)<', block)
        rec = re.search(r'class="recomm">\s*(?:<font[^>]*>)?\s*(\d+)', block)
        views = re.search(r'class="count"[^>]*>\s*(\d+)', block)
        if href.startswith("/"):
            href = "https://www.bobaedream.co.kr" + href
        out.append({
            "title": title.strip(),
            "url": href,
            "summary": "",
            "published": None,
            "comments": int(cmt.group(1)) if cmt else 0,
            "views": int(views.group(1)) if views else 0,
            "reactions": int(rec.group(1)) if rec else 0,
        })
    return label, out


def fetch_bobae():
    return fetch_bobae_board("best", "보배드림 베스트")


def fetch_bobae_humor():
    return fetch_bobae_board("humor", "보배드림 유머·이슈")


# ── 소스: 네이트판 톡커들의 선택 랭킹 (HTML) ────────────────────────
def fetch_pann_ranking(ranking_type, label):
    url = "https://pann.nate.com/talk/ranking"
    if ranking_type:
        url += "?rankingType=%s" % ranking_type
    page = http_get(url)
    out = []
    for block in re.split(r'<div class="rankNum">', page)[1:]:
        m = re.search(r'<h2><a href="(/talk/\d+)"[^>]*title="([^"]*)"', block)
        if not m:
            continue
        href, title = m.group(1), html.unescape(m.group(2))
        cmt = re.search(r'class="reple-num">\((\d+)\)', block)
        views = re.search(r'class="count">조회\s*([\d,]+)', block)
        rcm = re.search(r'class="rcm">추천\s*([\d,]+)', block)
        desc = re.search(r'<dd class="txt"><a[^>]*>(.*?)</a>', block, re.S)
        out.append({
            "title": title,
            "url": "https://pann.nate.com" + href,
            "summary": strip_tags(desc.group(1))[:160] if desc else "",
            "published": None,
            "comments": int(cmt.group(1)) if cmt else 0,
            "views": to_int(views.group(1)) if views else 0,
            "reactions": to_int(rcm.group(1)) if rcm else 0,
        })
    return label, out


def fetch_pann_life():
    return fetch_pann_ranking("life", "네이트판 톡커들의 선택")


def fetch_pann_total():
    return fetch_pann_ranking("total", "네이트판 인기글")


# ── 소스: 네이트판 게시판별 베스트 (HTML) ──────────────────────────
def fetch_pann_board(code, label):
    page = http_get("https://pann.nate.com/talk/c%s" % code)
    out, seen = [], set()
    for block in re.split(r"<li[ >]", page)[1:]:
        m = re.search(r'href="/talk/(\d+)"\s+title="([^"]*)"', block)
        if not m:
            continue
        pid, title = m.group(1), html.unescape(m.group(2))
        if pid in seen or not title:
            continue
        seen.add(pid)
        cmt = re.search(r'class="reple-num">\((\d+)\)', block)
        out.append({
            "title": title,
            "url": "https://pann.nate.com/talk/" + pid,
            "summary": "",
            "published": None,
            "comments": int(cmt.group(1)) if cmt else 0,
            "views": 0,
        })
    return label, out


def fetch_pann_marry():
    return fetch_pann_board("20025", "네이트판 결혼·시집·친정")


def fetch_pann_couple():
    return fetch_pann_board("20023", "네이트판 남편 VS 아내")


def fetch_pann_work():
    return fetch_pann_board("20019", "네이트판 회사생활")


def fetch_pann_parenting():
    return fetch_pann_board("20027", "네이트판 임신·출산·육아")


def fetch_pann_living():
    return fetch_pann_board("20001", "네이트판 사는얘기")


def fetch_pann_40():
    return fetch_pann_board("20004", "네이트판 40대 이야기")


# ── 소스: 82cook 자유게시판 (속풀이방, HTML) ───────────────────────
def fetch_cook82():
    page = http_get("https://www.82cook.com/entiz/enti.php?bn=15")
    out, seen = [], set()

    # 사이드 '최근 많이 읽은 글'
    for m in re.finditer(r'<a href="/entiz/read\.php\?num=(\d+)"\s+title="([^"]*)"', page):
        pid, title = m.group(1), html.unescape(m.group(2))
        if pid in seen:
            continue
        seen.add(pid)
        out.append({
            "title": title, "url": "https://www.82cook.com/entiz/read.php?num=" + pid,
            "summary": "", "published": None, "comments": 0, "views": 0,
            "hot_read": True,
        })

    # 본문 목록
    for block in re.split(r"<tr", page)[1:]:
        if "noticeList" in block[:60]:
            continue
        m = re.search(r'<td class="title">\s*<a\s+href="read\.php\?bn=15&amp;num=(\d+)[^"]*"[^>]*>(.*?)</a>', block, re.S)
        if not m:
            continue
        pid, title = m.group(1), strip_tags(m.group(2))
        if not title or pid in seen:
            continue
        seen.add(pid)
        cmt = re.search(r"<em>(\d+)</em>", m.group(2))
        date = re.search(r'class="regdate numbers" title="(\d{4}-\d{2}-\d{2} [\d:]+)"', block)
        views = re.findall(r'<td class="numbers">([\d,]+)</td>', block)
        out.append({
            "title": title,
            "url": "https://www.82cook.com/entiz/read.php?bn=15&num=" + pid,
            "summary": "",
            "published": parse_kst(date.group(1)) if date else None,
            "comments": int(cmt.group(1)) if cmt else 0,
            "views": to_int(views[-1]) if views else 0,
        })
    return "82cook 자유게시판", out


# ── 소스: 디시인사이드 실시간 베스트 (HTML) ────────────────────────
def fetch_dcbest():
    page = http_get("https://gall.dcinside.com/board/lists/?id=dcbest")
    out = []
    rows = re.findall(
        r'<tr class="ub-content[^"]*"[^>]*data-no="(\d+)"[^>]*data-type="([^"]*)"[^>]*>(.*?)</tr>',
        page, re.S)
    for no, typ, body in rows:
        if "notice" in typ or "ad" in typ.lower():
            continue
        m = re.search(r'<td class="gall_tit[^"]*">\s*<a href="([^"]+)"[^>]*>(.*?)</a>', body, re.S)
        if not m:
            continue
        href = m.group(1)
        title = strip_tags(re.sub(r'<em class="[^"]*"></em>', "", m.group(2)))
        if not title:
            continue
        views = re.search(r'class="gall_count">([\d\-]+)<', body)
        rec = re.search(r'class="gall_recommend">([\d\-]+)<', body)
        date = re.search(r'class="gall_date" title="([^"]+)"', body)
        if href.startswith("/"):
            href = "https://gall.dcinside.com" + href
        out.append({
            "title": title,
            "url": href,
            "summary": "",
            "published": parse_kst(date.group(1)) if date else None,
            "comments": 0,
            "views": to_int(views.group(1)) if views else 0,
            "reactions": to_int(rec.group(1)) if rec else 0,
        })
    return "디시 실시간 베스트", out


# ── 소스: 구글 뉴스 '사연' 검색 (RSS) ─────────────────────────
NEWS_QUERIES = [
    "부부 갈등 OR 아내 OR 남편 사연",
    "육아 OR 아빠 OR 학부모 사연",
    "직장인 OR 회사생활 OR 퇴사 사연",
    "용돈 OR 비상금 OR 생활비 사연",
]


def fetch_gnews():
    out = []
    for q in NEWS_QUERIES:
        url = ("https://news.google.com/rss/search?q=%s&hl=ko&gl=KR&ceid=KR:ko"
               % urllib.parse.quote(q))
        items = None
        for attempt in range(2):
            try:
                items = parse_rss(http_get(url))
                break
            except Exception as e:  # 429는 잠시 쉬고 한 번 더
                log("  · 뉴스 쿼리 재시도(%s): %s" % (q, e))
                time.sleep(3 + attempt * 3)
        if items is None:
            log("  · 뉴스 쿼리 건너뜀: %s" % q)
            continue
        for it in items[:15]:
            title = re.sub(r"\s+-\s+[^-]+$", "", it["title"])  # 뒤의 언론사명 제거
            out.append({
                "title": title.strip(),
                "url": it["link"],
                "summary": it["desc"][:160],
                "published": parse_kst(it.get("date", "")),
                "comments": 0,
                "views": 0,
            })
        time.sleep(1.2)
    return "구글 뉴스 사연", out


# ── 소스: 구글 트렌드 한국 (RSS) ─────────────────────────────
def fetch_trends():
    items = parse_rss(http_get("https://trends.google.com/trending/rss?geo=KR"))
    out = []
    for it in items:
        news = it.get("news") or []
        if news:
            ni = news[0]
            out.append({
                "title": (ni.get("news_item_title") or it["title"]).strip(),
                "url": ni.get("news_item_url") or "https://trends.google.com/trending?geo=KR",
                "summary": "실시간 인기 검색어: %s" % it["title"],
                "published": parse_kst(it.get("date", "")),
                "comments": 0, "views": 0,
                "traffic": it.get("traffic", ""),
            })
    return "구글 트렌드", out


SOURCES = [
    # 네이트판 — 부부·육아·직장 사연이 가장 많이 몰리는 곳
    ("pann_life", "네이트판 톡커들의 선택", fetch_pann_life, 5),
    ("pann_marry", "네이트판 결혼·시집·친정", fetch_pann_marry, 3),
    ("pann_couple", "네이트판 남편 VS 아내", fetch_pann_couple, 3),
    ("pann_living", "네이트판 사는얘기", fetch_pann_living, 3),
    ("pann_work", "네이트판 회사생활", fetch_pann_work, 3),
    ("pann_40", "네이트판 40대 이야기", fetch_pann_40, 2),
    ("pann_total", "네이트판 인기글", fetch_pann_total, 2),
    # 기존 커뮤니티
    ("ppomppu_free", "뽐뿌 자유게시판", fetch_ppomppu_free, 4),
    ("ppomppu_humor", "뽐뿌 유머게시판", fetch_ppomppu_humor, 3),
    ("clien", "클리앙 모두의공원", fetch_clien, 4),
    ("bobae", "보배드림 베스트", fetch_bobae, 4),
    ("bobae_humor", "보배드림 유머·이슈", fetch_bobae_humor, 3),
    ("cook82", "82cook 자유게시판", fetch_cook82, 4),
    ("dcbest", "디시 실시간 베스트", fetch_dcbest, 3),
    # 보충용
    ("gnews", "구글 뉴스 사연", fetch_gnews, 3),
    ("trends", "구글 트렌드", fetch_trends, 1),
]


# ── 점수·분류 ────────────────────────────────────────────────
def count_signals(low, words, per=2, cap=8):
    hits = [w for w in words if w in low]
    return min(len(hits) * per, cap), hits


def kw_hit(word, low):
    """키워드가 다른 단어의 일부로 잘못 걸리지 않게 확인한다."""
    text = low
    for comp in KW_MASK.get(word, []):
        if comp in text:
            text = text.replace(comp, " ")
    return word in text


def mask_false_positive(low):
    for w in MASK_WORDS:
        if w in low:
            low = low.replace(w, " ")
    return low


def score_item(title, summary, comments, views, reactions, published, now, source_key,
               prior=None):
    text = (title + " " + summary)
    low = mask_false_positive(text.lower())

    # 사건·정치·연예·증시·기사체·IT는 아예 후보에서 뺀다
    if any(w in low for w in BLOCK_ALL):
        return None
    if len(title) < 8 or len(title) > 70:
        return None

    cat_scores, matched = {}, []
    for cat, words in KEYWORDS.items():
        s = 0
        for w, weight in words:
            if kw_hit(w, low):
                s += weight
                matched.append(w)
        cat_scores[cat] = s
    prior = prior or SOURCE_CATEGORY.get(source_key)
    if prior and prior in cat_scores:
        cat_scores[prior] += 4
    best_cat = max(cat_scores.values() or [0])
    category = max(cat_scores, key=lambda c: cat_scores[c]) if cat_scores else "기타"
    if best_cat < 2:
        category = "기타"

    story_score = sum(w for word, w in STORY_WORDS if word in low)

    fp, _ = count_signals(low, SIGN_FIRST_PERSON, 2, 8)
    sp, _ = count_signals(low, SIGN_SPEECH, 2, 6)
    rc, _ = count_signals(low, SIGN_REACTION, 2, 6)
    tw, _ = count_signals(low, SIGN_TWIST, 2, 4)
    ask, _ = count_signals(low, SIGN_ASK, 3, 6)
    dad, _ = count_signals(low, SIGN_DAD, 3, 9)
    signal = fp + sp + rc + tw
    if "?" in title:
        signal += 2

    # 장르에 안 걸리고 썰 신호도 약하면 뺀다
    if best_cat < 3 and story_score < 3 and signal < 8:
        return None
    # 키워드 한둘만 스친 잡담·정보글은 뺄다 (사연 게시판은 반응이 크면 남긴다)
    if best_cat < 6 and story_score < 3 and signal < 6:
        keep = (prior and signal >= 4) or (source_key.startswith("pann") and (comments or 0) >= 100)
        if not keep:
            return None
    # 기사·트렌드는 훨씬 엄격하게 (인칭 썰이 아님)
    if source_key in NEWS_SOURCES:
        if best_cat < 6:
            return None
        # 한 달 넘은 기사는 지금 떡밥이 아니다
        if published and (now - published).days > 30:
            return None

    score = 10.0 + SOURCE_BIAS.get(source_key, 0) + best_cat * 1.1 + story_score * 1.4 + signal * 1.8
    if best_cat >= 9:
        score += 4
    score += min(comments, 300) / 12.0
    score += min(views, 30000) / 5000.0
    score += min(reactions or 0, 100) / 10.0
    # 40대 아빠 쪽 시점(우리 집 썰)에 힘을 싣고, 조언 구하는 글은 낮춘다
    score += dad
    score += rc * 0.8
    score -= ask * 1.5
    # 아내 시점 하소연(남편·시댁 이야기)은 트원스파파 화자와 맞지 않는다
    if dad == 0 and re.search(r"남편이|남편은|남편한테|남편 |시댁|시어머니|시누이", title):
        score -= 8
    if published:
        hours = (now - published).total_seconds() / 3600.0
        if hours <= 6:
            score += 5
        elif hours <= 24:
            score += 3
        elif hours <= 72:
            score += 1
        elif hours > 336:
            score -= 8
        elif hours > 240:
            score -= 4

    # 신문·방송 제목체("…" , "…에 따르면") 감점
    if re.search(r"(밝힌|전했다|주장|발표|확인됐)", title):
        score -= 6

    tags = []
    for words, tag in ANGLE_TAGS:
        if any(kw_hit(w, low) for w in words) and tag not in tags:
            tags.append(tag)
    tags = tags[:3]

    return {
        "score": round(score, 1),
        "category": category,
        "tags": tags,
        "matched": sorted(set(matched))[:6],
        "signal": signal,
    }


SUMMARY_JUNK = ("베스트글 자유게시판", "시사게시판", "검색 및 토픽필터", "로그인",
                "회원가입", "본문 바로가기", "커뮤니티 포털")


def summarizable(text):
    """사이트 메뉴·안내문이 요약으로 새어 들어온 경우를 걸러낸다."""
    if not text or len(text) < 20:
        return False
    if any(j in text for j in SUMMARY_JUNK):
        return False
    if text.count("게시판") >= 2:
        return False
    return True


def fetch_page_summary(url):
    """원문 페이지의 og:description/본문 글머리에서 한 줄 요약을 가져온다."""
    try:
        page = http_get(url, timeout=10)
    except Exception:
        return ""
    pats = [
        r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\'](.*?)["\']',
        r'<meta[^>]+content=["\'](.*?)["\'][^>]+property=["\']og:description["\']',
        r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']',
    ]
    for pat in pats:
        m = re.search(pat, page, re.S | re.I)
        if m:
            text = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()
            if summarizable(text):
                return text[:170]
    # og:description이 없거나 메뉴 문구면 본문 글머리에서 긁어본다
    if "bobaedream" in url:
        m = re.search(r'<div class="bodyCont"[^>]*>(.*?)<!--\s*본문 끝', page, re.S)
        if m:
            text = re.sub(r"\s+", " ", strip_tags(m.group(1))).strip()
            text = text.replace("클릭하시면 원본 이미지를 보실 수 있습니다.", " ")
            text = re.sub(r"\s+", " ", text).strip()
            if summarizable(text):
                return text[:170]
    body_pats = [
        r'<div[^>]+class="bodyCont"[^>]*>(.*?)</div>\s*</div>',
        r'<div[^>]+itemprop="articleBody"[^>]*>(.*?)</div>\s*</div>',
        r'<div[^>]+class="[^"]*(?:content|article|post|view)[^"]*"[^>]*>(.*?)</div>',
    ]
    for pat in body_pats:
        body = re.search(pat, page, re.S | re.I)
        if not body:
            continue
        text = re.sub(r"\s+", " ", strip_tags(body.group(1))).strip()
        if summarizable(text):
            return text[:170]
    return ""


def clean_title(t):
    t = re.sub(r"\s*\.(jpge?|gif|png|mp4)$", "", t.strip(), flags=re.I)
    t = re.sub(r"\s+(jpg|jpeg|png|gif)$", "", t, flags=re.I)
    t = re.sub(r"^\[[^\]]{1,6}\]\s*", "", t)
    t = re.sub(r"\s*:\s*(연예|사회|경제|정치|국제|스포츠|문화)\s*$", "", t)
    return re.sub(r"\s+", " ", t).strip()


def bigrams(s):
    s = re.sub(r"[^0-9a-z가-힣]", "", s.lower())
    return {s[i:i + 2] for i in range(len(s) - 1)}


def similar(a, b, thresh=0.25):
    """제목이 사실상 같은 이야기인지(다른 게시판 중복 게시) 본다."""
    A, B = bigrams(a), bigrams(b)
    if not A or not B:
        return False
    common = len(A & B)
    if common >= 5:          # 짧은 제목끼리도 "붕어빵"처럼 잡히게
        return True
    return common / float(len(A | B)) >= thresh


def norm_title(t):
    return re.sub(r"[^0-9a-z가-힣]", "", t.lower())


def build_why(item):
    bits = []
    if item["matched"]:
        bits.append("%s 키워드" % "·".join(item["matched"][:3]))
    if item["comments"]:
        bits.append("댓글 %d" % item["comments"])
    if item["views"]:
        bits.append("조회 %s" % format(item["views"], ","))
    if item.get("traffic"):
        bits.append("검색량 %s" % item["traffic"])
    return " · ".join(bits) if bits else "오늘 새로 올라온 글"


def load_previous_urls(now):
    """어제 이미 올렸던 소재는 순위를 낮춰 새 소재가 앞에 오게 한다(같은 날 재실행은 제외)."""
    try:
        with open(OUT_PATH, encoding="utf-8") as f:
            prev = json.load(f)
        prev_day = (prev.get("generated_at") or "")[:10]
        if prev_day == now.strftime("%Y-%m-%d"):
            return set()
        return {it.get("url") for it in prev.get("items", []) if it.get("url")}
    except Exception:
        return set()


def clean_summary(text):
    """네이트판 본문이 "회사생활 : ..."처럼 게시판 이름을 달고 오면 지운다."""
    text = (text or "").strip()
    return re.sub(
        r"^(?:회사생활|결혼/시집/친정|결혼·시집·친정|남편\s*vs\s*아내|임신/출산/육아|사는얘기|40대\s*이야기|톡커들의\s*선택)"
        r"(?:\s*[-–]\s*[^:]{1,12})?\s*[-–:]?\s*", "", text).strip()


def make_candidate(key, name, cap, it, scored, now):
    summary = clean_summary((it.get("summary") or "")[:160])
    return {
        "source_key": key,
        "source": name,
        "cap": cap,
        "title": it["title"],
        "url": html.unescape(it.get("url", "")),
        "summary": summary,
        "published": it["published"].strftime("%Y-%m-%d %H:%M") if it.get("published") else "",
        "comments": it.get("comments", 0),
        "views": it.get("views", 0),
        "traffic": it.get("traffic", ""),
        **scored,
    }


def collect(now, previous_urls):
    candidates, stats = [], []
    for key, label, fn, cap in SOURCES:
        try:
            name, items = fn()
        except Exception as e:
            stats.append({"name": label, "ok": False, "collected": 0, "error": str(e)[:120]})
            log("[SKIP] %s: %s" % (label, e))
            continue
        n = 0
        for raw in items:
            title = clean_title(raw.get("title") or "")
            if len(title) < 6:
                continue
            raw = dict(raw, title=title)
            scored = score_item(title, raw.get("summary", ""), raw.get("comments", 0),
                                raw.get("views", 0), raw.get("reactions", 0),
                                raw.get("published"), now, key)
            if not scored:
                continue
            scored["relaxed"] = False
            if raw.get("url") in previous_urls:
                scored["score"] = round(scored["score"] - 12, 1)
            candidates.append(make_candidate(key, name, cap, raw, scored, now))
            n += 1
        stats.append({"name": name, "ok": True, "collected": n})
        log("[OK] %s: %d건" % (name, n))
    return candidates, stats


def relax_pass(candidates, now):
    """후보가 적을 때 커뮤니티만 기준을 조금 풀어 한 번 더 훑는다."""
    have = {(c["url"], norm_title(c["title"])[:24]) for c in candidates}
    for key, label, fn, cap in SOURCES:
        if key in NEWS_SOURCES:
            continue
        try:
            name, items = fn()
        except Exception:
            continue
        for raw in items:
            title = clean_title(raw.get("title") or "")
            if len(title) < 8:
                continue
            low = mask_false_positive((title + " " + (raw.get("summary") or "")).lower())
            if any(w in low for w in BLOCK_ALL):
                continue
            cat_scores = {c: sum(w for word, w in ws if kw_hit(word, low)) for c, ws in KEYWORDS.items()}
            best = max(cat_scores.values() or [0])
            if best < 4:
                continue
            if (raw.get("url"), norm_title(title)[:24]) in have:
                continue
            scored = score_item(title, raw.get("summary", ""), raw.get("comments", 0),
                                raw.get("views", 0), raw.get("reactions", 0),
                                raw.get("published"), now, key)
            if not scored or scored["category"] == "기타":
                continue
            scored["relaxed"] = True
            candidates.append(make_candidate(key, name, cap, dict(raw, title=title), scored, now))
    return candidates


CAT_CAP = {"부부·가족": 14, "직장·사회": 10, "소비·일상": 8}
NEWS_CAP = 3


def select(candidates, limit, cat_cap=None, cap_scale=1.0, allow_news=True, min_score=0,
           avoid=None):
    """점수순으로 중복·출처·장르 상한을 지키며 고른다."""
    cat_cap = cat_cap or CAT_CAP
    picked, seen_titles, seen_urls = [], set(), set()
    per_source, per_cat = {}, {}
    news_n = 0
    avoid = avoid or set()
    for u in avoid:
        seen_urls.add(u)

    ordered = sorted(candidates, key=lambda x: -x["score"])
    for c in ordered:
        if len(picked) >= limit:
            break
        if c["category"] == "기타" or c["score"] < min_score:
            continue
        if c["source_key"] in NEWS_SOURCES:
            if not allow_news or news_n >= NEWS_CAP:
                continue
        nt = norm_title(c["title"])[:24]
        if not nt or nt in seen_titles or c["url"] in seen_urls:
            continue
        if any(similar(c["title"], p["title"]) for p in picked):
            continue
        if per_source.get(c["source_key"], 0) >= max(1, int(round(c["cap"] * cap_scale))):
            continue
        if per_cat.get(c["category"], 0) >= cat_cap.get(c["category"], 6):
            continue
        seen_titles.add(nt)
        seen_urls.add(c["url"])
        per_source[c["source_key"]] = per_source.get(c["source_key"], 0) + 1
        per_cat[c["category"]] = per_cat.get(c["category"], 0) + 1
        if c["source_key"] in NEWS_SOURCES:
            news_n += 1
        picked.append(c)
    return picked


def main():
    now = datetime.now(KST)
    previous_urls = load_previous_urls(now)

    candidates, stats = collect(now, previous_urls)
    log("후보 %d건" % len(candidates))

    # 1) 커뮤니티 썰만으로 목표치를 채운다(기사는 뒤로)
    non_news = [c for c in candidates if c["source_key"] not in NEWS_SOURCES]
    picked = select(non_news, MAX_ITEMS, allow_news=False, min_score=24)

    # 2) 부족하면 기사·트렌드 보충
    if len(picked) < TARGET_MIN:
        picked = select(candidates, MAX_ITEMS, allow_news=True, min_score=24)

    # 3) 그래도 부족하면 점수 문턱을 낮춘다
    if len(picked) < TARGET_MIN:
        picked = select(candidates, MAX_ITEMS, allow_news=True, min_score=22)

    # 4) 출처·장르 상한까지 풀어서 채운다
    if len(picked) < TARGET_MIN:
        picked = select(candidates, MAX_ITEMS,
                        cat_cap={k: v + 5 for k, v in CAT_CAP.items()},
                        cap_scale=1.8, allow_news=True, min_score=18)

    # 5) 후보 자체가 모자라면 기준을 풀어 한 번 더 긁는다
    if len(picked) < TARGET_MIN:
        candidates = relax_pass(candidates, now)
        log("완화 수집 후 후보 %d건" % len(candidates))
        non_news = [c for c in candidates if c["source_key"] not in NEWS_SOURCES]
        picked = select(non_news, MAX_ITEMS, allow_news=False, min_score=20)
        if len(picked) < TARGET_MIN:
            picked = select(candidates, MAX_ITEMS,
                            cat_cap={k: v + 8 for k, v in CAT_CAP.items()},
                            cap_scale=2.5, allow_news=True, min_score=14)

    if not picked:
        log("수집된 소재가 없습니다. 기존 radar.json을 유지합니다.")
        return 1

    # 요약이 없는 카드는 원문 페이지에서 한 줄 설명을 가져와 채운다
    filled = 0
    for c in picked:
        if filled >= 16:
            break
        if c["summary"] and len(c["summary"]) >= 15:
            continue
        text = fetch_page_summary(c["url"])
        if text:
            c["summary"] = clean_summary(text)
            filled += 1
        time.sleep(0.2)

    # 본문를 긁어보니 불륜·성적 표현이 섞인 글은 빼고 뒤 후보로 메운다
    def dirty(c):
        low = (c["title"] + " " + c["summary"]).lower()
        return any(w in low for w in BLOCK_AFTER_SUMMARY)

    dropped = [c for c in picked if dirty(c)]
    if dropped:
        picked = [c for c in picked if not dirty(c)]
        log("본문 확인 후 제외: %d건" % len(dropped))
        if len(picked) < TARGET_MIN:
            seen = {c["url"] for c in picked}
            extra = select(candidates, MAX_ITEMS, allow_news=True, min_score=16, avoid=seen)
            for c in extra:
                if len(picked) >= TARGET_MIN:
                    break
                if dirty(c):
                    continue
                if any(similar(c["title"], p["title"])
                       or norm_title(c["title"])[:24] == norm_title(p["title"])[:24]
                       for p in picked):
                    continue
                picked.append(c)

    picked.sort(key=lambda c: -c["score"])

    items = []
    for c in picked:
        summary = c["summary"] if len(c["summary"] or "") >= 15 else ""
        items.append({
            "id": hashlib.sha1((c["url"] + c["title"]).encode("utf-8")).hexdigest()[:10],
            "title": c["title"],
            "source": c["source"],
            "url": c["url"],
            "summary": summary or "원문에서 사연 확인 후 6컷으로 풀어보세요.",
            "why": build_why(c),
            "category": c["category"],
            "tags": c["tags"] or ["일상 썰"],
            "comments": c["comments"],
            "views": c["views"],
            "published": c["published"],
            "score": c["score"],
        })

    cat_count = {}
    for it in items:
        cat_count[it["category"]] = cat_count.get(it["category"], 0) + 1

    data = {
        "generated_at": now.isoformat(timespec="seconds"),
        "generated_label": now.strftime("%Y-%m-%d %H:%M KST"),
        "count": len(items),
        "categories": cat_count,
        "sources": stats,
        "items": items,
    }

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    log("저장 완료: %s (%d건 / %s)" % (OUT_PATH, len(items), cat_count))
    return 0


if __name__ == "__main__":
    sys.exit(main())
