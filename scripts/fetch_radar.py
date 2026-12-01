#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
트윈스파파 소재 레이더 — 매일 한국 공개 커뮤니티/뉴스에서 '40대 유부남 썰툰' 소재 후보를 모은다.

원칙: 기사·사건·정치·연예는 걷어내고, 1인칭으로 터지는 웃기고 공감되는 썰
      (부부·육아·직장·소비 반전담)에만 높은 점수를 준다.

- 표준 라이브러리만 사용 (GitHub Actions 러너에서 추가 설치 없이 동작)
- 소스 하나가 막히거나 형식이 바뀌어도 나머지로 계속 진행한다
- 결과: docs/data/radar.json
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
    ],
    "직장·사회": [
        ("회사", 5), ("직장", 6), ("상사", 6), ("부장", 5), ("과장", 4), ("팀장", 5),
        ("사장", 4), ("동료", 4), ("후배", 4), ("선배", 4), ("야근", 5), ("회식", 5),
        ("퇴사", 5), ("월급", 5), ("연봉", 5), ("승진", 4), ("알바", 4), ("손님", 4),
        ("민원", 4), ("출근", 4), ("거래처", 4), ("면접", 4), ("진상", 6), ("클레임", 5),
        ("사무실", 4), ("점장", 4), ("연차", 4), ("휴가", 3), ("퇴근", 4), ("결재", 4),
        ("업무", 3), ("보고서", 3), ("계약서", 3), ("사원", 3), ("대리", 3), ("인턴", 4),
    ],
    "소비·일상": [
        ("용돈", 6), ("비상금", 6), ("카드값", 6), ("적금", 4), ("대출", 4), ("지출", 4),
        ("가격", 3), ("할인", 3), ("마트", 3), ("편의점", 3), ("중고", 4), ("당근", 3),
        ("리뷰", 3), ("환불", 4), ("장바구니", 3), ("관리비", 4), ("지름", 3), ("사기당", 3),
        ("장보기", 3), ("코스트코", 3), ("다이소", 3), ("쿠팡", 2), ("배송", 3), ("교환", 3),
        ("구독", 3), ("요금", 3), ("전기요금", 4), ("보험료", 4), ("주차비", 4), ("세차", 3),
        ("기름값", 4), ("외식", 3), ("배달비", 4), ("통신비", 4), ("택배", 3), ("배달", 3),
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
    "떠난 아빠", "장례", "빈소",
]
BLOCK_POLITICS = [
    "대통령", "국회", "검찰", "탄핵", "선거", "여당", "야당", "정부", "장관", "의원",
    "정당", "국힘", "민주당", "총리", "청와대", "대선", "총선", "북한", "미사일",
    "여론조사", "특검", "공수처", "법안", "예산", "심의", "국정", "여야", "정책",
    "이재명", "윤석열", "한동훈", "이낙연", "문재인", "유시민", "최배근", "김어준",
    "진보", "보수", "좌파", "우파", "정치", "시녀", "변절", "국민의힘", "민주당",
]
BLOCK_ENT = [
    "아이돌", "걸그룹", "보이그룹", "컴백", "앨범", "콘서트", "열애", "결별", "소속사",
    "시청률", "예능", "드라마", "배우", "가수", "연예인", "팬미팅", "데뷔", "복귀",
    "무대", "직캠", "팬덤", "멤버", "그룹", "라방", "아이브", "리센느", "카리나",
    "마운자로", "비만약", "다이어트약", "포미닛", "본캐부캐",
]
BLOCK_MONEY = [
    "증시", "코스피", "코스닥", "환율", "금리", "부동산", "청약", "재건축", "집값",
    "수출", "수입", "달러", "한은", "한국은행", "잠정", "GDP", "경상수지", "무역수지",
    "물량", "지수", "통계청", "소비자물가", "주식", "투자", "코인", "수익률", "펀드",
    "비트코인", "코인", "주가", "공모주", "IPO", "펀드", "증권", "회장", "재벌",
]
BLOCK_MEDIA = [
    "특보", "속보", "단독", "종합", "브리핑", "인터뷰", "발표했다", "밝혔다", "밝혀져",
    "조사 결과", "전문가", "칼럼", "사설", "기자", "앵커", "통신", "알려졌다", "[단독]",
    "[속보]", "[영상]", "[포토]", "[그래픽]",
]
BLOCK_TECH = [
    "코딩", "개발자", "서버", "아이폰", "갤럭시", "안드로이드", "ios", "업데이트",
    "와이파이", "공유기", "그래픽카드", "cpu", "gpu", "게임", "스팀", "콘솔", "렌더",
]
BLOCK_ALL = BLOCK_HEAVY + BLOCK_POLITICS + BLOCK_ENT + BLOCK_MONEY + BLOCK_MEDIA + BLOCK_TECH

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
}

# 썰 다운 글감임을 알려주는 신호
STORY_WORDS = [("썰", 5), ("사연", 5), ("실화", 4), ("어이없", 5), ("황당", 5),
               ("레전드", 4), ("웃기", 4), ("웃긴", 4), ("빡치", 3), ("기가", 3),
               ("고민", 3), ("하소연", 5), ("결혼지옥", 5), ("기싸움", 5), ("난처", 4),
               ("당황", 4), ("개빡", 4), ("빡침", 4), ("단톡", 3), ("조언", 4)]

# 1인칭 썰이 터지는 커뮤니티에 가산점 (기사보다 위)
SOURCE_BIAS = {
    "ppomppu_free": 8.0, "ppomppu_humor": 4.0, "clien": 8.0, "bobae": 7.0,
    "gnews": -6.0, "trends": -12.0,
}
NEWS_SOURCES = {"gnews", "trends"}

ANGLE_TAGS = [
    (["아내", "와이프", "마누라", "아내한테", "집사람"], "아내와의 기싸움"),
    (["남편"], "남편 잔소리"),
    (["용돈", "비상금", "카드값"], "용돈·비상금 봉변"),
    (["육아", "아들", "딸", "아이", "애들", "초등", "학부모"], "육아 현실"),
    (["회사", "직장", "상사", "부장", "팀장", "회식", "야근"], "직장 생존기"),
    (["퇴사", "연봉", "이직", "승진"], "퇴사·연봉 각"),
    (["명절", "시댁", "처가", "장모", "시어머니"], "명절·가족 모임"),
    (["중고", "당근", "환불", "리뷰"], "중고거래·소비"),
    (["배달", "택배", "편의점", "마트"], "생활 밀착"),
    (["결혼지옥", "하소연", "고민"], "부부 갈등 사연"),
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
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            dt = datetime.strptime(raw, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(KST)
        except Exception:
            continue
    return None


# ── 소스 1·2: 뽐뿌 자유/유머 (RSS) ─────────────────────────────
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


# ── 소스 3: 클리앙 모두의공원 (HTML) ─────────────────────────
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


# ── 소스 4: 보배드림 베스트 (HTML) ─────────────────────────────
def fetch_bobae():
    out = []
    blocks = []
    for p in (1, 2):
        try:
            page = http_get("https://www.bobaedream.co.kr/list?code=best&page=%d" % p)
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
        out.append({
            "title": title.strip(),
            "url": "https://www.bobaedream.co.kr" + href,
            "summary": "",
            "published": None,
            "comments": int(cmt.group(1)) if cmt else 0,
            "views": int(views.group(1)) if views else 0,
            "reactions": int(rec.group(1)) if rec else 0,
        })
    return "보배드림 베스트", out


# ── 소스 5: 구글 뉴스 '사연' 검색 (RSS) ─────────────────────────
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


# ── 소스 6: 구글 트렌드 한국 (RSS) ─────────────────────────────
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
    ("ppomppu_free", "뽐뿌 자유게시판", fetch_ppomppu_free, 5),
    ("ppomppu_humor", "뽐뿌 유머게시판", fetch_ppomppu_humor, 4),
    ("clien", "클리앙 모두의공원", fetch_clien, 4),
    ("bobae", "보배드림 베스트", fetch_bobae, 4),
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


def score_item(title, summary, comments, views, reactions, published, now, source_key):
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
    signal = fp + sp + rc + tw + ask
    if "?" in title:
        signal += 2

    # 장르에 안 걸리고 썰 신호도 약하면 뺀다
    if best_cat < 3 and story_score < 3 and signal < 8:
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


def fetch_page_summary(url):
    """원문 페이지의 og:description/description에서 한 줄 요약을 가져온다."""
    try:
        page = http_get(url, timeout=12)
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
            text = html.unescape(strip_tags(m.group(1))).strip()
            text = re.sub(r"\s+", " ", text)
            if len(text) >= 20:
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


def similar(a, b, thresh=0.5):
    A, B = bigrams(a), bigrams(b)
    if not A or not B:
        return False
    return len(A & B) / float(len(A | B)) >= thresh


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


def main():
    now = datetime.now(KST)
    candidates = []
    stats = []
    previous_urls = load_previous_urls(now)

    for key, label, fn, cap in SOURCES:
        try:
            name, items = fn()
            n = 0
            for it in items:
                title = clean_title(it.get("title") or "")
                if len(title) < 6:
                    continue
                scored = score_item(title, it.get("summary", ""), it.get("comments", 0),
                                    it.get("views", 0), it.get("reactions", 0),
                                    it.get("published"), now, key)
                if not scored:
                    continue
                scored["relaxed"] = False
                if it.get("url") in previous_urls:
                    scored["score"] = round(scored["score"] - 12, 1)
                candidates.append({
                    "source_key": key,
                    "source": name,
                    "cap": cap,
                    "title": title,
                    "url": it.get("url", ""),
                    "summary": (it.get("summary") or "")[:160],
                    "published": it["published"].strftime("%Y-%m-%d %H:%M") if it.get("published") else "",
                    "comments": it.get("comments", 0),
                    "views": it.get("views", 0),
                    "traffic": it.get("traffic", ""),
                    **scored,
                })
                n += 1
            stats.append({"name": name, "ok": True, "collected": n})
            log("[OK] %s: %d건" % (name, n))
        except Exception as e:
            stats.append({"name": label, "ok": False, "collected": 0, "error": str(e)[:120]})
            log("[SKIP] %s: %s" % (label, e))

    # 장르 후보가 적으면 기준을 조금 풀어 한 번 더 훑는다 (커뮤니티만)
    if len(candidates) < 10:
        for key, label, fn, cap in SOURCES:
            if key in NEWS_SOURCES:
                continue
            try:
                name, items = fn()
            except Exception:
                continue
            for it in items:
                title = clean_title(it.get("title") or "")
                if len(title) < 8:
                    continue
                low = mask_false_positive((title + " " + (it.get("summary") or "")).lower())
                if any(w in low for w in BLOCK_ALL):
                    continue
                cat_scores = {c: sum(w for word, w in ws if kw_hit(word, low)) for c, ws in KEYWORDS.items()}
                best = max(cat_scores.values() or [0])
                if best < 4:
                    continue
                scored = score_item(title, it.get("summary", ""), it.get("comments", 0),
                                    it.get("views", 0), it.get("reactions", 0),
                                    it.get("published"), now, key)
                if not scored or scored["category"] == "기타":
                    continue
                scored["relaxed"] = True
                candidates.append({
                    "source_key": key, "source": name, "cap": cap,
                    "title": title, "url": it.get("url", ""),
                    "summary": (it.get("summary") or "")[:160],
                    "published": it["published"].strftime("%Y-%m-%d %H:%M") if it.get("published") else "",
                    "comments": it.get("comments", 0), "views": it.get("views", 0),
                    "traffic": it.get("traffic", ""), **scored,
                })

    # 중복 제거 + 커뮤니티 썰 우선, 기사는 보충용으로만
    candidates.sort(key=lambda x: -x["score"])
    picked, seen_titles, seen_urls, per_source, per_cat = [], set(), set(), {}, {}
    MAX_ITEMS = 12
    CAT_CAP = {"부부·가족": 6, "직장·사회": 6, "소비·일상": 4}
    COMMUNITY_MIN, COMMUNITY_MAX = 6, 9

    def acceptable(c):
        nt = norm_title(c["title"])[:24]
        if not nt or nt in seen_titles or c["url"] in seen_urls or c["category"] == "기타":
            return False
        if any(similar(c["title"], p["title"]) for p in picked):
            return False
        if per_source.get(c["source_key"], 0) >= c["cap"]:
            return False
        if per_cat.get(c["category"], 0) >= CAT_CAP.get(c["category"], 4):
            return False
        return True

    def take(c):
        seen_titles.add(norm_title(c["title"])[:24])
        seen_urls.add(c["url"])
        per_source[c["source_key"]] = per_source.get(c["source_key"], 0) + 1
        per_cat[c["category"]] = per_cat.get(c["category"], 0) + 1
        picked.append(c)

    # 1) 커뮤니티 썰부터 (최대 9건)
    for c in candidates:
        if c["source_key"] in NEWS_SOURCES:
            continue
        if acceptable(c):
            take(c)
        if len(picked) >= COMMUNITY_MAX:
            break

    # 2) 기사·트렌드로 빈자리 채우기 (최대 12건)
    for c in candidates:
        if len(picked) >= MAX_ITEMS:
            break
        if c in picked:
            continue
        if acceptable(c):
            take(c)

    # 3) 커뮤니티가 적을 때만 제한을 풀어 더 채운다
    if len(picked) < COMMUNITY_MIN:
        for c in candidates:
            if len(picked) >= MAX_ITEMS:
                break
            if c in picked or c["category"] == "기타":
                continue
            nt = norm_title(c["title"])[:24]
            if not nt or nt in seen_titles or c["url"] in seen_urls:
                continue
            if any(similar(c["title"], p["title"]) for p in picked):
                continue
            take(c)

    # 4) 그래도 10건이 안 되면 카테고리 제한까지 풀고 채운다
    if len(picked) < 10:
        for c in candidates:
            if len(picked) >= 10:
                break
            if c in picked or c["category"] == "기타":
                continue
            nt = norm_title(c["title"])[:24]
            if not nt or nt in seen_titles or c["url"] in seen_urls:
                continue
            if any(similar(c["title"], p["title"]) for p in picked):
                continue
            take(c)

    if not picked:
        log("수집된 소재가 없습니다. 기존 radar.json을 유지합니다.")
        return 1

    # 요약이 없는 카드는 원문 페이지에서 한 줄 설명을 가져와 채운다
    filled = 0
    for c in picked:
        if filled >= 8:
            break
        if c["summary"] and len(c["summary"]) >= 15:
            continue
        text = fetch_page_summary(c["url"])
        if text:
            c["summary"] = text
            filled += 1
        time.sleep(0.2)

    picked.sort(key=lambda c: -c["score"])

    items = []
    for c in picked:
        items.append({
            "id": hashlib.sha1((c["url"] + c["title"]).encode("utf-8")).hexdigest()[:10],
            "title": c["title"],
            "source": c["source"],
            "url": c["url"],
            "summary": c["summary"] or "원문에서 사연 확인 후 6컷으로 풀어보세요.",
            "why": build_why(c),
            "category": c["category"],
            "tags": c["tags"] or ["일상 썰"],
            "comments": c["comments"],
            "views": c["views"],
            "published": c["published"],
            "score": c["score"],
        })

    data = {
        "generated_at": now.isoformat(timespec="seconds"),
        "generated_label": now.strftime("%Y-%m-%d %H:%M KST"),
        "count": len(items),
        "sources": stats,
        "items": items,
    }

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    log("저장 완료: %s (%d건)" % (OUT_PATH, len(items)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
