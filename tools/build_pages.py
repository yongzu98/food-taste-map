"""지역별 '○○ 주변 맛집' 정적 페이지 + sitemap.xml 생성.

검색엔진(구글·네이버)은 자바스크립트로 그리는 지도 앱 안의 내용을 잘 읽지 못하므로,
웹 출처 사용자 데이터(tools/curators.json)를 지역별 HTML로 미리 만들어 둔다.
카카오 검색 결과(좌표·주소 등)는 넣지 않는다 — 가게 이름·종류·메뉴·요약 메모·원문 링크만 사용.

사용법:  python3 tools/build_pages.py   → docs/area/*.html, docs/sitemap.xml 갱신
"""
import json, html, os, datetime
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://yongzu98.github.io/food-taste-map/'
OUT = os.path.join(ROOT, 'docs', 'area')

# (주소 슬러그, 화면 이름, 검색어에 쓰일 다른 이름, 포함할 기준역)
AREAS = [
    ('seongsu', '성수역', ['성수', '서울숲', '뚝섬'], ['성수역', '서울숲역', '뚝섬역']),
    ('gangnam', '강남역', ['강남', '뱅뱅사거리'], ['강남역']),
    ('yeoksam', '역삼역', ['역삼', '역삼동'], ['역삼역']),
    ('sinnonhyeon', '신논현·신사', ['신논현', '논현', '신사', '가로수길'], ['신논현역', '강남구청역', '신사역']),
    ('samseong', '삼성역', ['삼성동', '코엑스', '선릉'], ['삼성역']),
    ('dogok', '도곡·매봉', ['도곡', '매봉', '양재천'], ['매봉역', '도곡역']),
    ('yeouido', '여의도', ['여의도역', '여의나루', 'IFC', '더현대'], ['여의도역', '여의나루역', '샛강역']),
    ('gwanghwamun', '광화문', ['광화문역', '종로', '종각'], ['광화문역']),
    ('cityhall', '시청역', ['시청', '서울시청', '정동'], ['시청역']),
    ('euljiro', '을지로', ['을지로3가', '을지로입구', '충무로', '힙지로'], ['을지로3가역', '을지로4가역', '을지로입구역', '충무로역']),
    ('mapo', '마포·공덕', ['공덕', '마포역', '광흥창'], ['공덕역', '마포역', '광흥창역', '효창공원앞역']),
    ('hapjeong', '합정·홍대', ['합정', '홍대', '상수', '망원', '신촌'], ['합정역', '상수역', '망원역', '신촌역']),
    ('yongsan', '용산·삼각지', ['용산', '삼각지', '신용산', '용리단길', '남영'], ['삼각지역', '신용산역', '남영역']),
    ('sangam', '상암 DMC', ['상암', 'DMC', '디지털미디어시티'], ['디지털미디어시티역']),
    ('guro', '구로디지털단지', ['구디', '구로', '가산', '신도림'], ['구로디지털단지역']),
    ('magok', '마곡', ['마곡나루', '발산'], ['마곡역']),
    ('pangyo', '판교', ['판교역', '판교테크노밸리'], ['판교역']),
    ('bundang', '분당', ['서현', '야탑', '정자', '미금'], ['서현역', '야탑역', '정자역', '미금역']),
    ('bangi', '방이·잠실', ['방이동', '잠실', '송파'], ['방이역']),
    ('munjeong', '문정', ['문정역', '문정동', '법조타운'], ['문정역']),
]
MIN_PLACES = 3
# 폐업이 확인된 가게 (앱에서는 카카오 검색으로 자동으로 빠지지만, 정적 페이지는 직접 제외)
CLOSED = {'우리마키'}

e = lambda s: html.escape(str(s or ''), quote=True)

CSS = """*{box-sizing:border-box}body{margin:0;background:#F9FAFB;color:#191F28;font:400 16px/1.6 Pretendard,-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR",sans-serif;letter-spacing:-.02em}
a{color:#1B64DA}main{max-width:720px;margin:0 auto;padding:24px 20px 64px}
.crumb{font-size:14px;color:#6B7684}.crumb a{color:#6B7684;text-decoration:none}
h1{font-size:28px;line-height:1.3;margin:12px 0 8px;letter-spacing:-.03em}h2{font-size:20px;margin:36px 0 12px}
.lead{color:#4E5968;margin:0 0 20px}
.cta{display:block;text-align:center;background:#3182F6;color:#fff;text-decoration:none;font-weight:700;border-radius:14px;padding:15px;margin:20px 0}
.cta:hover{background:#2272EB}
.card{background:#fff;border-radius:16px;padding:16px 18px;margin:10px 0;box-shadow:0 2px 6px rgba(0,23,51,.06)}
.card h3{font-size:17px;margin:0 0 2px}.meta{color:#6B7684;font-size:14px}.memo{margin:6px 0 4px}
.src{font-size:13px;color:#8B95A1}.src a{color:#8B95A1}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}.chips a{background:#fff;border:1px solid #E5E8EB;border-radius:999px;padding:6px 12px;font-size:14px;text-decoration:none;color:#333D4B}
.note{background:#E8F3FF;border-radius:12px;padding:12px 14px;font-size:14px;color:#333D4B;margin:16px 0}
footer{color:#8B95A1;font-size:13px;margin-top:40px}"""


def page(title, desc, canonical, body, ld):
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(canonical)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="음식 취향 지도">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(canonical)}">
<meta property="og:image" content="{SITE}og.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body><main>
{body}
<footer>음식 취향 지도 · 가게 정보는 공개된 블로그·매거진 글을 요약한 것이며 원문 링크를 함께 남겼어요. 영업 여부는 방문 전 카카오맵에서 확인해 주세요.</footer>
</main></body>
</html>
"""


def main():
    data = json.load(open(os.path.join(ROOT, 'tools', 'curators.json'), encoding='utf-8'))
    os.makedirs(OUT, exist_ok=True)
    today = datetime.date.today().isoformat()
    built = []
    for slug, name, alias, stations in AREAS:
        rows = OrderedDict()  # 가게 이름 → 추천 목록 (같은 가게를 여러 출처가 추천하면 한 카드로)
        for c in data:
            for p in c['places']:
                if p['near'] not in stations or p['name'] in CLOSED:
                    continue
                key = p['name'].split(' ')[0]
                r = rows.setdefault(key, {'name': p['name'], 'cat': p['cat'], 'menu': p['menu'], 'refs': []})
                r['refs'].append((c, p))
        if len(rows) < MIN_PLACES:
            continue
        items = list(rows.values())
        # 여러 곳에서 추천했거나 별점이 높은 가게를 먼저
        items.sort(key=lambda r: (-len(r['refs']), -max(p['rating'] for _, p in r['refs'])))
        n = len(items)
        cats = sorted({r['cat'] for r in items}, key=lambda x: -sum(1 for r in items if r['cat'] == x))
        title = f"{name} 주변 맛집 · 직장인 점심 추천 {n}곳 | 음식 취향 지도"
        top = ', '.join(r['name'].split(' ')[0] for r in items[:4])
        desc = f"{name} 주변 직장인 점심 맛집 {n}곳. {top} 등 {', '.join(cats[:4])} 맛집을 블로그·매거진 원문 링크와 함께 정리했어요. 내 입맛과 비슷한 사람이 좋아한 곳만 골라볼 수도 있어요."
        url = f"{SITE}area/{slug}.html"
        cards = []
        for r in items:
            refs = ''.join(
                f'<div class="src">· <a href="{e(p.get("url") or c["source_url"])}" rel="nofollow noopener" target="_blank">{e(c["nick"])}</a> — {e(p["memo"])}</div>'
                for c, p in r['refs'])
            cards.append(f'<article class="card"><h3>{e(r["name"])}</h3><div class="meta">{e(r["cat"])}{" · " + e(r["menu"]) if r["menu"] else ""}'
                         f'{" · " + str(len(r["refs"])) + "곳에서 추천" if len(r["refs"]) > 1 else ""}</div>{refs}</article>')
        others = ''.join(f'<a href="{s}.html">{e(nm)}</a>' for s, nm, *_ in AREAS if s != slug and s in BUILT_SLUGS)
        body = f"""<nav class="crumb"><a href="../">음식 취향 지도</a> › <a href="./">지역별 맛집</a> › {e(name)}</nav>
<h1>{e(name)} 주변 맛집<br>직장인 점심 추천 {n}곳</h1>
<p class="lead">{e(name)}({e(', '.join(alias[:3]))}) 근처에서 직장인들이 점심으로 자주 찾는 곳을, 공개된 블로그·매거진 글에서 모아 정리했어요. 광고 대신 <b>출처가 분명한 추천</b>만 담았어요.</p>
<a class="cta" href="../">내 입맛에 맞는 {e(name)} 맛집만 보기 →</a>
<div class="note">음식 취향 지도에 내가 가본 맛집 5곳만 별점을 남기면, 입맛이 비슷한 사람을 찾아서 그 사람들이 좋아한 곳을 먼저 보여드려요. 가입 없이 바로 쓸 수 있어요.</div>
<h2>{e(name)} 점심 맛집 목록</h2>
{''.join(cards)}
<a class="cta" href="../">지도에서 {e(name)} 맛집 보기 →</a>
<h2>다른 지역 직장인 맛집</h2><div class="chips">{others}</div>"""
        ld = [{
            "@context": "https://schema.org", "@type": "ItemList", "name": f"{name} 주변 직장인 점심 맛집",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": {"@type": "Restaurant", "name": r['name'], "servesCuisine": r['cat']}} for i, r in enumerate(items)]
        }, {
            "@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "음식 취향 지도", "item": SITE},
                {"@type": "ListItem", "position": 2, "name": "지역별 맛집", "item": SITE + "area/"},
                {"@type": "ListItem", "position": 3, "name": f"{name} 주변 맛집", "item": url}]
        }]
        open(os.path.join(OUT, slug + '.html'), 'w', encoding='utf-8').write(page(title, desc, url, body, ld))
        built.append((slug, name, n))
    # 지역 목록 페이지
    lst = ''.join(f'<a class="card" style="display:block;text-decoration:none;color:inherit" href="{s}.html"><h3>{e(nm)} 주변 맛집</h3><div class="meta">직장인 점심 추천 {n}곳</div></a>' for s, nm, n in built)
    body = f"""<nav class="crumb"><a href="../">음식 취향 지도</a> › 지역별 맛집</nav>
<h1>지역별 직장인 점심 맛집</h1><p class="lead">서울·경기 주요 업무지구 근처 맛집을, 출처가 분명한 블로그·매거진 글에서 모았어요.</p>
<a class="cta" href="../">내 입맛에 맞는 맛집 찾기 →</a>{lst}"""
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "지역별 직장인 점심 맛집", "url": SITE + "area/"}
    open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(
        page('지역별 직장인 점심 맛집 모음 | 음식 취향 지도', '성수·강남·여의도·광화문·을지로·판교 등 직장인이 많은 지역의 점심 맛집을 출처 있는 추천으로 모았어요.', SITE + 'area/', body, ld))
    urls = [SITE, SITE + 'area/'] + [f'{SITE}area/{s}.html' for s, _, _ in built]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(
        f'  <url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n' for u in urls) + '</urlset>\n'
    open(os.path.join(ROOT, 'docs', 'sitemap.xml'), 'w', encoding='utf-8').write(sm)
    for s, nm, n in built:
        print(f'{nm}: {n}곳')


def _built_slugs():
    data = json.load(open(os.path.join(ROOT, 'tools', 'curators.json'), encoding='utf-8'))
    near = {p['near'] for c in data for p in c['places']}
    out = set()
    for slug, _, _, st in AREAS:
        names = {p['name'].split(' ')[0] for c in data for p in c['places'] if p['near'] in st and p['name'] not in CLOSED}
        if len(names) >= MIN_PLACES:
            out.add(slug)
    return out


BUILT_SLUGS = _built_slugs()
if __name__ == '__main__':
    main()
