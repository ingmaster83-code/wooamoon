# -*- coding: utf-8 -*-
"""우아달 정적 사이트 생성기 — 시군구별 월출·월몰, 월령·달 모양, 보름달·삭 시각, 정월대보름·추석 달맞이 시각(천문 계산 ephem, API 키 불필요).
입력: data/regions.json (우아일출과 같은 시군구 대표 좌표)
출력: _site/ (시군구 페이지 + 월별 14개월, 날짜별 전국 표(14개월), 보름달·삭 목록, 대보름·추석 순위, 안내, 검색 인덱스, sitemap). 매월 다시 만들어 14개월이 굴러간다.
계산: 달 윗부분 기준 월출·월몰(대기굴절 반영, ephem 기본 대기), 월령·조명률은 해당 날짜 21:00(KST) 기준, 음력은 korean-lunar-calendar.
"""
import collections, datetime as dt, json, shutil, sys

import ephem

from common import *  # noqa

sys.stdout.reconfigure(encoding="utf-8")
DATA = ROOT / "data"
TODAY = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).date()
WD = "월화수목금토일"
ORDER = ["서울", "부산", "대구", "인천", "전남광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남", "전북", "경북", "경남", "제주"]
_MOON, _cache, _ph = ephem.Moon(), {}, {}


def kst(d):
    return d.datetime() + dt.timedelta(hours=9)


def hm(m):
    return "--:--" if m is None else "%02d:%02d" % ((m // 60) % 24, m % 60)


def phase(d):
    """(월령 일, 조명률 %, 이름, 이모지) — 해당 날짜 21:00 KST"""
    v = _ph.get(d)
    if v is None:
        t = ephem.Date(dt.datetime(d.year, d.month, d.day, 21) - dt.timedelta(hours=9))
        _MOON.compute(t)
        age = float(t - ephem.previous_new_moon(t))
        ill = _MOON.phase
        for lim, name, em in ((1.8, "그믐·삭", "🌑"), (5.5, "초승달", "🌒"), (9.0, "상현달", "🌓"), (13.0, "차오르는 달", "🌔"), (16.0, "보름달", "🌕"), (20.5, "기우는 달", "🌖"), (24.0, "하현달", "🌗"), (27.7, "그믐달", "🌘")):
            if age < lim:
                break
        else:
            name, em = "그믐·삭", "🌑"
        v = (age, ill, name, em)
        _ph[d] = v
    return v


def moon(r, d):
    """(월출, 월몰) 분 — 그날 안에 없으면 None"""
    key = (r["i"], d)
    v = _cache.get(key)
    if v is None:
        o = ephem.Observer()
        o.lon, o.lat, o.elevation = str(r["x"]), str(r["y"]), 0
        base = dt.datetime(d.year, d.month, d.day)
        o.date = ephem.Date(base - dt.timedelta(hours=9))
        res = []
        for fn in (o.next_rising, o.next_setting):
            try:
                t = kst(fn(_MOON))
                res.append(int((t - base).total_seconds() // 60 + (1 if t.second >= 30 else 0)) if t < base + dt.timedelta(days=1) else None)
            except (ephem.AlwaysUpError, ephem.NeverUpError):
                res.append(None)
        v = tuple(res)
        _cache[key] = v
    return v


def load():
    rows = json.loads((DATA / "regions.json").read_text(encoding="utf-8"))
    rs = [dict(s=s, g=g, x=x, y=y, n=n) for s, g, x, y, n in rows]
    rs.sort(key=lambda r: (ORDER.index(r["s"]) if r["s"] in ORDER else 99, r["g"]))
    for i, r in enumerate(rs):
        r["i"] = i
    return rs


def month_list():
    out, y, m = [], TODAY.year, TODAY.month
    for _ in range(14):
        out.append((y, m))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def days_of(y, m):
    d = dt.date(y, m, 1)
    while d.month == m:
        yield d
        d += dt.timedelta(days=1)


def rlink(r):
    return '<a href="/region/%s/%s/">%s %s</a>' % (q(r["s"]), q(r["g"]), esc(r["s"]), esc(r["g"]))


def day_table(r, ds):
    rows = []
    for d in ds:
        a, b = moon(r, d)
        age, ill, name, em = phase(d)
        rows.append("<tr><th>%d월 %d일(%s)</th><td>%s</td><td>%s</td><td>%.1f일</td><td>%s %s</td><td>%d%%</td></tr>" % (d.month, d.day, WD[d.weekday()], hm(a), hm(b), age, em, name, round(ill)))
    return '<div class="tbl-wrap"><table class="tbl"><tr><th>날짜</th><th>월출</th><th>월몰</th><th>월령</th><th>달 모양</th><th>밝은 면</th></tr>%s</table></div>' % "".join(rows)


def lunar_solar(y, m, d):
    from korean_lunar_calendar import KoreanLunarCalendar
    c = KoreanLunarCalendar()
    c.setLunarDate(y, m, d, False)
    return dt.date.fromisoformat(c.SolarIsoFormat())


def events(start, end):
    """보름·삭 목록: [(종류, KST datetime, 거리km)]"""
    out = []
    t = ephem.Date(dt.datetime(start.year, start.month, start.day) - dt.timedelta(hours=9))
    stop = ephem.Date(dt.datetime(end.year, end.month, end.day) - dt.timedelta(hours=9))
    while True:
        f, n = ephem.next_full_moon(t), ephem.next_new_moon(t)
        nx, kind = (f, "보름") if f < n else (n, "삭")
        if nx > stop:
            break
        _MOON.compute(nx)
        out.append((kind, kst(nx), _MOON.earth_distance * 149597870.7))
        t = ephem.Date(nx + 1)
    return out


def page_region(r, by_s, months):
    s, g = r["s"], r["g"]
    place = "%s %s" % (s, g)
    cur = list(days_of(TODAY.year, TODAY.month))
    data = {}
    for y, m in months[:4]:
        for d in days_of(y, m):
            a, b = moon(r, d)
            age, ill, name, em = phase(d)
            data["%04d-%02d-%02d" % (y, m, d.day)] = [a, b, round(age * 10), round(ill), name, em]
    body = ['<div class="page-head"><h1>%s 월출·월몰 시간</h1><p>오늘 달 모양, 월령, 월출·월몰 시각과 월별 시간표</p></div>' % esc(place),
            '<div class="hero"><div class="today-box" id="today"><div><small>오늘 월출</small><b id="t-rise">-</b></div><div><small>오늘 월몰</small><b id="t-set">-</b></div><div><small>오늘의 달</small><b id="t-name">-</b></div><div><small>월령 · 밝은 면</small><b id="t-age">-</b></div></div>'
            '<p id="t-date" style="margin-top:10px"></p></div>', ad(),
            '<h2 class="group-title">앞으로 7일</h2><div class="tbl-wrap"><table class="tbl" id="week"><tr><th>날짜</th><th>월출</th><th>월몰</th><th>달 모양</th></tr></table></div>',
            '<script>window.MOON=%s;</script><script src="/assets/js/today.js"></script>' % json.dumps(data, ensure_ascii=False, separators=(",", ":")),
            '<h2 class="group-title">%d월 월출·월몰 시간표</h2>' % TODAY.month, day_table(r, cur),
            '<h2 class="group-title">월별 시간표</h2><div class="chips">%s</div>' % "".join('<a class="chip" href="/region/%s/%s/%04d-%02d/">%d년 %d월</a>' % (q(s), q(g), y, m, y, m) for y, m in months),
            '<h2 class="group-title">같은 지역의 다른 시군구</h2><div class="chips">%s</div>' % "".join('<a class="chip" href="/region/%s/%s/">%s</a>' % (q(s), q(o["g"]), esc(o["g"])) for o in by_s[s] if o is not r),
            '<div class="note-box">%s 대표 좌표(동경 %.2f°, 북위 %.2f°) 기준 계산값입니다. 달은 하루 약 50분씩 늦게 뜨고, 그날 뜨거나 지는 시각이 없는 날은 "--:--"로 표시합니다.</div>' % (esc(place), r["x"], r["y"])]
    nxt = next((e for e in events(TODAY, TODAY + dt.timedelta(days=45)) if e[0] == "보름"), None)
    faq = [("%s에서 오늘 달은 몇 시에 뜨나요?" % place, "이 페이지 맨 위에서 오늘의 월출·월몰 시각을 볼 수 있습니다. 월출은 매일 평균 50분 정도 늦어집니다."),
           ("다음 보름달은 언제인가요?", ("%s %d월 %d일 %s에 보름달(망)이 됩니다." % (nxt[1].year if nxt[1].year != TODAY.year else "", nxt[1].month, nxt[1].day, nxt[1].strftime("%H:%M")) if nxt else "보름달 페이지에서 확인하세요.") + " 이 시각은 달이 가장 둥근 순간이고, 달이 뜨는 시각은 위치마다 다릅니다."),
           ("월령이란 무엇인가요?", "새로운 달(삭)이 된 때부터 지난 날수입니다. 월령 약 14.8일이 보름달, 약 7.4일이 상현달, 약 22일이 하현달입니다. 이 사이트의 월령은 해당 날짜 21시(한국시간) 기준입니다.")]
    path = "/region/%s/%s/" % (s, g)
    write(path, layout(path, "%s 월출 월몰 시간 - 오늘 달 모양·월령" % place, "%s의 오늘 월출·월몰 시각과 달 모양, 월령. 월별 시간표와 보름달 시각을 확인하세요." % place, "\n".join(body), faq, [("홈", "/"), (s, "/region/%s/" % s), (g, path)], coupang=True), "0.9")
    for i, (y, m) in enumerate(months):
        ds = list(days_of(y, m))
        nav = ""
        if i > 0:
            nav += '<a class="chip" href="/region/%s/%s/%04d-%02d/">‹ %d월</a> ' % (q(s), q(g), months[i - 1][0], months[i - 1][1], months[i - 1][1])
        if i < len(months) - 1:
            nav += '<a class="chip" href="/region/%s/%s/%04d-%02d/">%d월 ›</a>' % (q(s), q(g), months[i + 1][0], months[i + 1][1], months[i + 1][1])
        ev = [e for e in events(ds[0], ds[-1] + dt.timedelta(days=1)) if e[1].month == m]
        evs = " ".join("%s: %d일 %s." % ("보름달" if k == "보름" else "삭(그믐)", t.day, t.strftime("%H:%M")) for k, t, _ in ev)
        lead = "%s의 %d년 %d월 월출·월몰 시간표입니다. %s" % (place, y, m, evs)
        mb = ['<div class="page-head"><h1>%s %d년 %d월 월출·월몰 시간표</h1><p>월출, 월몰, 월령, 달 모양, 밝은 면</p></div>' % (esc(place), y, m), '<p class="lead">%s</p>' % esc(lead), ad(), day_table(r, ds),
              '<div class="chips">%s<a class="chip" href="/region/%s/%s/">%s 오늘의 달</a></div>' % (nav, q(s), q(g), esc(place))]
        p = "/region/%s/%s/%04d-%02d/" % (s, g, y, m)
        write(p, layout(p, "%s %d년 %d월 월출 월몰 시간표" % (place, y, m), "%s의 %d년 %d월 날짜별 월출·월몰 시각과 월령, 달 모양 시간표입니다. %s" % (place, y, m, evs), "\n".join(mb),
                        [("%s %d월 보름달은 언제 뜨나요?" % (place, m), evs or "이 달에는 보름이 없거나 다음 달에 있습니다.")], [("홈", "/"), (s, "/region/%s/" % s), (g, "/region/%s/%s/" % (s, g)), ("%d년 %d월" % (y, m), p)], coupang=True), "0.5")


def page_dates(rs, months):
    allds = [d for y, m in months for d in days_of(y, m)]
    seoul = [r for r in rs if r["s"] == "서울"][0]
    for d in allds:
        age, ill, name, em = phase(d)
        rows = []
        for r in rs:
            a, b = moon(r, d)
            rows.append("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (rlink(r), hm(a), hm(b)))
        a, b = moon(seoul, d)
        p = "/date/%04d-%02d-%02d/" % (d.year, d.month, d.day)
        lead = "%d년 %d월 %d일(%s) 서울 종로구의 월출은 %s, 월몰은 %s입니다. 이날 달은 %s %s(월령 %.1f일, 밝은 면 %d%%)입니다." % (d.year, d.month, d.day, WD[d.weekday()], hm(a), hm(b), em, name, age, round(ill))
        body = ['<div class="page-head"><h1>%d년 %d월 %d일 월출·월몰 시간 — 전국 시군구</h1><p>%s %s · 월령 %.1f일</p></div>' % (d.year, d.month, d.day, em, name, age), '<p class="lead">%s</p>' % esc(lead), ad(),
                '<div class="tbl-wrap"><table class="tbl"><tr><th>시군구</th><th>월출</th><th>월몰</th></tr>%s</table></div>' % "".join(rows),
                '<div class="chips"><a class="chip" href="/date/">다른 날짜 보기</a></div>']
        write(p, layout(p, "%d년 %d월 %d일 월출 월몰 시간·달 모양 - 전국" % (d.year, d.month, d.day), "%d월 %d일 전국 월출·월몰 시각과 달 모양(%s). 서울은 월출 %s, 월몰 %s입니다." % (d.month, d.day, name, hm(a), hm(b)), "\n".join(body),
                         [("%d월 %d일 달 모양은 어떤가요?" % (d.month, d.day), "%s(월령 %.1f일, 밝은 면 %d%%)입니다." % (name, age, round(ill)))], [("홈", "/"), ("날짜별", "/date/"), ("%d월 %d일" % (d.month, d.day), p)], coupang=True), "0.5")
    chips = "".join('<h2 class="group-title">%d년 %d월</h2><div class="chips">%s</div>' % (y, m, "".join('<a class="chip" href="/date/%04d-%02d-%02d/">%s %d일</a>' % (d.year, d.month, d.day, phase(d)[3], d.day) for d in days_of(y, m))) for y, m in months)
    write("/date/", layout("/date/", "날짜별 월출 월몰 시간·달 모양", "앞으로 14개월 날짜별 전국 월출·월몰 시각과 달 모양을 확인하세요.", '<div class="page-head"><h1>날짜별 월출·월몰 시간</h1></div>' + ad() + chips, None, [("홈", "/"), ("날짜별", "/date/")]), "0.8")


def page_phases(rs):
    start, end = TODAY, TODAY + dt.timedelta(days=430)
    ev = events(start, end)
    for kind, slug, name, desc in (("보름", "fullmoon", "보름달(망)", "달이 가장 둥근 순간"), ("삭", "newmoon", "삭(그믐달·새달)", "달이 태양과 같은 방향이라 보이지 않는 순간")):
        rows = ""
        for k, t, dist in ev:
            if k != kind:
                continue
            sp = " · 슈퍼문(지구와의 거리 %s km)" % "{:,}".format(int(round(dist, -2))) if kind == "보름" and dist <= 360000 else ""
            seoul = [r for r in rs if r["s"] == "서울"][0]
            a, b = moon(seoul, t.date())
            rows += "<tr><td>%d년 %d월 %d일(%s)</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (t.year, t.month, t.day, WD[t.weekday()], t.strftime("%H:%M"), "월출 %s" % hm(a) if kind == "보름" else "-", ("슈퍼문 · %skm" % "{:,}".format(int(round(dist, -2)))) if sp else "{:,}km".format(int(round(dist, -2))))
        body = ['<div class="page-head"><h1>%s 날짜·시각 — 앞으로 14개월</h1><p>%s</p></div>' % (name, desc), ad(), '<div class="tbl-wrap"><table class="tbl"><tr><th>날짜</th><th>시각(KST)</th><th>서울 월출</th><th>지구와의 거리</th></tr>%s</table></div>' % rows,
                '<div class="note-box">%s는 순간(시각)이고, 눈으로 보기에는 전날·다음 날 밤도 거의 둥급니다. 슈퍼문은 지구와의 거리가 36만 km 이하일 때로 표시했습니다.</div>' % name,
                '<div class="chips"><a class="chip" href="/fullmoon/">보름달</a><a class="chip" href="/newmoon/">삭</a><a class="chip" href="/holiday/">정월대보름·추석 달맞이</a></div>']
        faq = [("다음 %s는 언제인가요?" % name.split("(")[0], "목록 맨 위의 날짜가 가장 가까운 %s입니다." % name)]
        write("/%s/" % slug, layout("/%s/" % slug, "%s 날짜와 시각 - 앞으로 14개월" % name.split("(")[0], "앞으로 14개월 %s 날짜와 정확한 시각(KST), 서울 월출, 슈퍼문 여부를 정리했습니다." % name.split("(")[0], "\n".join(body), faq, [("홈", "/"), (name.split("(")[0], "/%s/" % slug)], coupang=True), "0.9")


def page_holidays(rs):
    items = []
    for label, lm, ld, slug in (("정월대보름", 1, 15, "daeboreum"), ("추석", 8, 15, "chuseok")):
        d = None
        for y in (TODAY.year, TODAY.year + 1):
            s = lunar_solar(y, lm, ld)
            if s >= TODAY:
                d = s
                break
        if not d:
            continue
        rows = sorted(((moon(r, d)[0], r) for r in rs if moon(r, d)[0] is not None), key=lambda v: (v[0], v[1]["i"]))
        full = [e for e in events(d - dt.timedelta(days=3), d + dt.timedelta(days=3)) if e[0] == "보름"]
        fs = ("가장 둥근 시각은 %d월 %d일 %s입니다. " % (full[0][1].month, full[0][1].day, full[0][1].strftime("%H:%M"))) if full else ""
        seoul = [r for r in rs if r["s"] == "서울"][0]
        sa = moon(seoul, d)[0]
        lead = "%d년 %s은 양력 %d월 %d일(%s)입니다. 서울 종로구에서는 %s에 달이 뜨고, %s달맞이는 달이 뜬 직후가 좋습니다." % (d.year, label, d.month, d.day, WD[d.weekday()], hm(sa), fs)
        tbl = '<div class="tbl-wrap"><table class="tbl"><tr><th>순위</th><th>시군구</th><th>월출</th></tr>%s</table></div>' % "".join("<tr><td>%d</td><td>%s</td><td>%s</td></tr>" % (i + 1, rlink(r), hm(a)) for i, (a, r) in enumerate(rows))
        p = "/%s/%d/" % (slug, d.year)
        body = ['<div class="page-head"><h1>%d년 %s 달 뜨는 시각 — 전국 시군구</h1><p>양력 %d월 %d일 기준</p></div>' % (d.year, label, d.month, d.day), '<p class="lead">%s</p>' % esc(lead), ad(), tbl,
                '<div class="note-box">월출 시각은 시군구 대표 좌표 기준 계산값이며 지형·건물에 가려지면 실제로 보이는 시각은 더 늦습니다. 날씨는 반영하지 않았습니다.</div>']
        write(p, layout(p, "%d년 %s 달 뜨는 시간 - 전국 시군구 월출 시각" % (d.year, label), "%d년 %s(양력 %d월 %d일) 달 뜨는 시각을 전국 시군구별로 정리했습니다. 서울 월출 %s." % (d.year, label, d.month, d.day, hm(sa)), "\n".join(body),
                         [("%d년 %s에 달은 몇 시에 뜨나요?" % (d.year, label), "서울 종로구 기준 %s입니다. 동쪽 지역이 조금 더 일찍 뜹니다." % hm(sa))], [("홈", "/"), ("달맞이", "/holiday/"), (label, p)], coupang=True), "0.9")
        items.append((label, d, p, hm(sa)))
    cards = "".join('<a class="card" href="%s"><b>%d년 %s</b><span>양력 %d월 %d일 · 서울 월출 %s</span></a>' % (p, d.year, l, d.month, d.day, t) for l, d, p, t in items)
    write("/holiday/", layout("/holiday/", "정월대보름·추석 달 뜨는 시간", "정월대보름과 추석 보름달이 뜨는 시각을 전국 시군구별로 확인하세요.", '<div class="page-head"><h1>정월대보름·추석 달맞이</h1></div>' + ad() + '<div class="card-grid">%s</div>' % cards, None, [("홈", "/"), ("달맞이", "/holiday/")]), "0.8")
    return items


def build():
    rs = load()
    months = month_list()
    by_s = collections.defaultdict(list)
    for r in rs:
        by_s[r["s"]].append(r)
    print("시군구", len(rs), "달", months[0], "~", months[-1])
    OUT.mkdir(parents=True, exist_ok=True)
    for ch in OUT.iterdir():
        shutil.rmtree(ch) if ch.is_dir() else ch.unlink()
    for r in rs:
        page_region(r, by_s, months)
    for s in ORDER:
        if s not in by_s:
            continue
        L = by_s[s]
        rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (rlink(r), hm(moon(r, TODAY)[0]), hm(moon(r, TODAY)[1])) for r in L)
        body = ['<div class="page-head"><h1>%s 월출·월몰 시간</h1><p>시군구별 오늘(%d월 %d일) 월출·월몰</p></div>' % (esc(s), TODAY.month, TODAY.day), '<p class="lead">%s의 %d개 시군구 월출·월몰 시각입니다(빌드 기준일). 오늘 값은 시군구 페이지에서 확인하세요.</p>' % (esc(s), len(L)), ad(),
                '<div class="tbl-wrap"><table class="tbl"><tr><th>시군구</th><th>월출</th><th>월몰</th></tr>%s</table></div>' % rows]
        write("/region/%s/" % s, layout("/region/%s/" % s, "%s 월출 월몰 시간 - 시군구별" % s, "%s %d개 시군구의 월출·월몰 시각과 달 모양을 확인하세요." % (s, len(L)), "\n".join(body), None, [("홈", "/"), ("지역별", "/region/"), (s, "/region/%s/" % s)], coupang=True), "0.7")
    cards = "".join('<a class="card" href="/region/%s/"><b>%s</b><span>%d곳</span></a>' % (q(s), esc(s), len(by_s[s])) for s in ORDER if s in by_s)
    write("/region/", layout("/region/", "지역별 월출 월몰 시간", "시도·시군구별 월출·월몰 시각을 확인하세요.", '<div class="page-head"><h1>지역별 월출·월몰 시간</h1></div>' + ad() + '<div class="card-grid">%s</div>' % cards, None, [("홈", "/"), ("지역별", "/region/")]), "0.8")
    page_dates(rs, months)
    page_phases(rs)
    hol = page_holidays(rs)
    seoul = [r for r in rs if r["s"] == "서울"][0]
    data = {}
    for d in (TODAY + dt.timedelta(days=i) for i in range(5)):
        a, b = moon(seoul, d)
        age, ill, name, em = phase(d)
        data["%04d-%02d-%02d" % (d.year, d.month, d.day)] = [a, b, round(age * 10), round(ill), name, em]
    nxt = [e for e in events(TODAY, TODAY + dt.timedelta(days=45)) if e[0] == "보름"]
    body = ['<div class="hero"><h1>오늘 달은 몇 시에 뜰까?</h1><p>전국 %d개 시군구의 월출·월몰, 월령, 달 모양, 보름달 시각을 확인하세요</p>'
            '<div class="today-box" id="today" data-home="1"><div><small>서울 종로구 오늘 월출</small><b id="t-rise">-</b></div><div><small>오늘 월몰</small><b id="t-set">-</b></div><div><small>오늘의 달</small><b id="t-name">-</b></div><div><small>월령 · 밝은 면</small><b id="t-age">-</b></div></div><p id="t-date" style="margin-top:10px"></p></div>' % len(rs),
            '<div class="search-box"><input id="q" type="search" placeholder="시군구 검색 (예: 강릉시, 해운대, 제주시)" autocomplete="off"><div id="sr" class="sr-list"></div></div>',
            '<script>window.MOON=%s;</script><script src="/assets/js/today.js"></script>' % json.dumps(data, ensure_ascii=False, separators=(",", ":")), ad(),
            '<h2 class="group-title">보름달·달맞이</h2><div class="card-grid"><a class="card" href="/fullmoon/"><b>보름달 날짜·시각</b><span>%s</span></a><a class="card" href="/newmoon/"><b>삭(그믐) 날짜·시각</b><span>앞으로 14개월</span></a>%s</div>' % (
                ("다음 보름달 %d월 %d일 %s" % (nxt[0][1].month, nxt[0][1].day, nxt[0][1].strftime("%H:%M"))) if nxt else "앞으로 14개월", "".join('<a class="card" href="%s"><b>%d년 %s</b><span>서울 월출 %s</span></a>' % (p, d.year, l, t) for l, d, p, t in hol)),
            '<h2 class="group-title">지역별</h2><div class="card-grid">%s</div>' % cards, '<script src="/assets/js/search.js"></script>']
    faq = [("월출·월몰 시각은 어떻게 계산했나요?", "달의 위치를 천문 계산으로 구해 달 윗부분이 지평선에 닿는 순간(대기굴절 반영)을 월출·월몰로 했습니다. 시군구 대표 좌표 기준입니다."),
           ("달은 왜 매일 늦게 뜨나요?", "달이 지구 둘레를 돌기 때문에 매일 평균 50분 정도 늦게 뜹니다. 보름달은 해 질 무렵에 뜨고 그믐은 한낮에 뜹니다."),
           ("한국천문연구원 값과 같은가요?", "같은 방식의 계산이라 보통 1~2분 이내로 일치합니다. 공식 값이 필요하면 한국천문연구원 천문우주지식정보를 확인하세요.")]
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": "우아달", "url": BASE + "/", "potentialAction": {"@type": "SearchAction", "target": BASE + "/?q={q}", "query-input": "required name=q"}}]
    write("/", layout("/", "오늘 월출 월몰 시간·달 모양 - 전국 %d개 시군구 | 우아달" % len(rs), "오늘 달이 몇 시에 뜨고 지는지, 월령과 달 모양, 보름달 시각을 전국 %d개 시군구별로 확인하세요." % len(rs), "\n".join(body), faq, None, "website", ld), "1.0")
    idx = [[r["g"], "/region/%s/%s/" % (r["s"], r["g"]), r["s"], "", ""] for r in rs]
    (OUT / "search_index.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    pages_static()
    finish()


def pages_static():
    body = ['<div class="page-head"><h1>달 모양과 월출 시간 보는 방법</h1></div>', ad(),
            '<h2 class="group-title">용어</h2><ul class="lead"><li><b>월출·월몰</b> — 달이 지평선 위로 올라오는·내려가는 시각입니다. 하루에 한 번만 있거나 없는 날도 있습니다.</li><li><b>월령</b> — 새달(삭)부터 지난 날수. 약 14.8일이 보름달입니다.</li><li><b>삭·망</b> — 삭은 달이 보이지 않는 순간, 망은 보름달이 가장 둥근 순간입니다.</li><li><b>슈퍼문</b> — 보름달이 지구와 가까울 때 평소보다 크고 밝게 보이는 현상입니다.</li></ul>',
            '<h2 class="group-title">달 보기 팁</h2><ul class="lead"><li>보름달은 해 질 무렵 동쪽에서 뜹니다. 일몰 시각은 <a href="https://wooailchul.wooahouse.com">우아일출</a>에서 확인하세요.</li><li>초승달·그믐달은 해 뜨기 전이나 해 진 직후 하늘이 어두워지기 전에 잠깐 보입니다.</li><li>구름과 빛 공해는 계산에 반영되지 않습니다.</li></ul>']
    write("/guide/", layout("/guide/", "달 모양과 월출 시간 보는 방법", "월출·월몰·월령·삭·망의 의미와 달 보는 요령을 정리했습니다.", "\n".join(body), None, [("홈", "/"), ("이용 안내", "/guide/")]), "0.4")
    body = ['<div class="page-head"><h1>계산 방법</h1></div>', '<p class="lead">우아달의 시각은 천문 계산 라이브러리(PyEphem)로 시군구 대표 좌표에서 달의 위치를 구한 <b>참고값</b>입니다. 대표 좌표는 한국관광공사 TourAPI에 등록된 해당 시군구 장소들의 좌표 중앙값이며 고도는 0m로 가정합니다. 월령·조명률은 해당 날짜 21시(한국시간) 기준이고, 음력 날짜는 한국천문연구원 음양력 자료에 기반한 라이브러리로 변환했습니다. 월별 표는 매달 1일 갱신해 앞으로 14개월을 제공합니다.</p>']
    write("/about/", layout("/about/", "계산 방법", "우아달의 월출·월몰 계산 방법과 한계를 설명합니다.", "\n".join(body), None, [("홈", "/"), ("계산 방법", "/about/")]), "0.3")
    body = ['<div class="page-head"><h1>개인정보처리방침</h1></div>', '<p class="lead">우아달은 회원가입·로그인 없이 이용하며 개인정보를 수집하지 않습니다. 사이트 개선을 위해 Google Analytics를 사용하고, 광고 게재를 위해 Google AdSense와 쿠팡 파트너스를 사용하며 이 과정에서 쿠키가 사용될 수 있습니다.</p>']
    write("/privacy/", layout("/privacy/", "개인정보처리방침", "우아달 개인정보처리방침", "\n".join(body), None, [("홈", "/"), ("개인정보처리방침", "/privacy/")]), sitemap=False)


def finish():
    shutil.copytree(ROOT / "assets", OUT / "assets")
    for nf in ROOT.glob("naver*.html"):
        shutil.copy(nf, OUT / nf.name)
    today = TODAY.isoformat()
    urls = "".join("<url><loc>%s%s</loc><lastmod>%s</lastmod><priority>%s</priority></url>" % (BASE, q(p), today, pr) for p, pr in WRITTEN)
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</urlset>\n' % urls, encoding="utf-8")
    (OUT / "robots.txt").write_text("User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % BASE, encoding="utf-8")
    (OUT / "CNAME").write_text("wooamoon.wooahouse.com\n", encoding="utf-8")
    nf = layout("/404.html", "페이지를 찾을 수 없습니다", "요청한 페이지를 찾을 수 없습니다.", '<div class="page-head"><h1>페이지를 찾을 수 없습니다</h1></div><div class="chips"><a class="chip" href="/">홈으로</a><a class="chip" href="/region/">지역별</a><a class="chip" href="/fullmoon/">보름달</a></div>', None, None, noindex=True)
    (OUT / "404.html").write_text(nf, encoding="utf-8")
    print("페이지", len(WRITTEN), "(sitemap)")


if __name__ == "__main__":
    build()
