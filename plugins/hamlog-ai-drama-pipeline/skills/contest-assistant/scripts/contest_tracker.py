#!/usr/bin/env python3
"""공모전 트래커 — 마감 D-day, 제출 서류 체크리스트, 자체 평가 점수, 캘린더/대시보드.

데이터는 contests.json (기본: 현재 폴더, --db 로 변경)에 저장한다. 표준 라이브러리만 사용.

명령:
  add       공모전 등록 (--id --name --deadline "YYYY-MM-DD HH:MM" --criteria --docs --milestone ...)
  list      D-day 순 목록 (--all: 마감 지난 것/제출 완료 포함)
  show ID   상세
  check ID N [N ...]   서류 번호 완료 처리 (--undo)
  status ID STATUS [--receipt TEXT]
  score ID "항목=점수,..." [--note TEXT]
  milestone ID "이름:YYYY-MM-DD[ HH:MM]"
  due [--days 7]       임박 마감/마일스톤
  ics [--out contests.ics]
  dashboard [--out dashboard.html]
  remove ID
"""
import argparse, html, json, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

KST = timezone(timedelta(hours=9))
STATUSES = ["planning", "drafting", "reviewing", "submitted", "result", "dropped"]
STATUS_KO = {"planning": "기획중", "drafting": "작성중", "reviewing": "검토중",
             "submitted": "제출완료", "result": "결과발표", "dropped": "포기"}
DONE = {"submitted", "result", "dropped"}


def now():
    return datetime.now(KST)


def parse_dt(s):
    s = s.strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            d = datetime.strptime(s, fmt)
            if fmt == "%Y-%m-%d":
                d = d.replace(hour=23, minute=59)
            return d.replace(tzinfo=KST)
        except ValueError:
            pass
    sys.exit(f"날짜 형식 오류: {s!r} (예: 2026-12-20 18:00)")


def fmt_dt(d):
    return d.strftime("%Y-%m-%d %H:%M")


def dday(d):
    days = (d.date() - now().date()).days
    if days > 0:
        return f"D-{days}"
    if days == 0:
        left = d - now()
        if left.total_seconds() < 0:
            return "지남"
        return f"D-DAY ({int(left.total_seconds() // 3600)}시간 남음)"
    return f"D+{-days}"


class DB:
    def __init__(self, path):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text("utf-8")) if self.path.exists() else {"contests": []}

    def save(self):
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), "utf-8")

    def get(self, cid):
        for c in self.data["contests"]:
            if c["id"] == cid:
                return c
        sys.exit(f"없는 ID: {cid}  (list 로 확인)")


def deadline(c):
    return parse_dt(c["deadline"])


def docs_progress(c):
    docs = c.get("docs", [])
    return sum(1 for d in docs if d["done"]), len(docs)


def cmd_add(db, a):
    if any(c["id"] == a.id for c in db.data["contests"]):
        sys.exit(f"이미 있는 ID: {a.id}")
    dl = parse_dt(a.deadline)
    criteria = []
    for part in filter(None, (a.criteria or "").split(",")):
        name, _, pts = part.rpartition(":")
        if not name:
            name, pts = pts, "0"
        criteria.append({"name": name.strip(), "points": float(pts)})
    ms = []
    for m in a.milestone or []:
        name, _, when = m.partition(":")
        ms.append({"name": name.strip(), "at": fmt_dt(parse_dt(when))})
    if not ms:
        for name, days in (("기획 확정", 14), ("제작/작성 완료", 3), ("최종 점검", 1)):
            t = dl - timedelta(days=days)
            if t > now():
                ms.append({"name": name, "at": fmt_dt(t), "auto": True})
    c = {
        "id": a.id, "name": a.name, "deadline": fmt_dt(dl), "url": a.url or "",
        "method": a.method or "", "status": "planning", "criteria": criteria,
        "docs": [{"name": d.strip(), "done": False} for d in (a.docs or "").split(",") if d.strip()],
        "milestones": ms, "scores": [], "receipt": "", "memo": a.memo or "",
        "created": fmt_dt(now()),
    }
    if len(a.deadline.strip()) == 10:
        c["memo"] = (c["memo"] + " " if c["memo"] else "") + "[마감 시각 미기재 → 23:59 가정, 확인 필요]"
    db.data["contests"].append(c)
    db.save()
    print(f"등록: {c['name']} — 마감 {c['deadline']} ({dday(dl)})")
    show(c)


def cmd_list(db, a):
    cs = sorted(db.data["contests"], key=deadline)
    if not a.all:
        cs = [c for c in cs if c["status"] not in DONE and deadline(c) >= now()]
    if not cs:
        print("진행 중인 공모전 없음")
        return
    print(f"{'D-day':<20} {'ID':<12} {'상태':<6} {'서류':<6} 이름")
    for c in cs:
        d, n = docs_progress(c)
        docs = f"{d}/{n}" if n else "-"
        print(f"{dday(deadline(c)):<20} {c['id']:<12} {STATUS_KO[c['status']]:<6} {docs:<6} {c['name']}  (마감 {c['deadline']})")


def show(c):
    dl = deadline(c)
    print(f"\n■ {c['name']}  [{c['id']}]  {STATUS_KO[c['status']]}")
    print(f"  마감: {c['deadline']} KST  {dday(dl)}")
    if c.get("url"): print(f"  링크: {c['url']}")
    if c.get("method"): print(f"  접수: {c['method']}")
    if c.get("memo"): print(f"  메모: {c['memo']}")
    if c.get("receipt"): print(f"  접수증빙: {c['receipt']}")
    if c["criteria"]:
        print("  심사기준: " + ", ".join(f"{x['name']}({x['points']:g})" for x in c["criteria"]))
    if c["docs"]:
        d, n = docs_progress(c)
        print(f"  제출 서류 {d}/{n}:")
        for i, doc in enumerate(c["docs"], 1):
            print(f"    {i}. [{'x' if doc['done'] else ' '}] {doc['name']}")
    if c["milestones"]:
        print("  마일스톤:")
        for m in sorted(c["milestones"], key=lambda m: m["at"]):
            print(f"    - {m['at']}  {m['name']}  ({dday(parse_dt(m['at']))})")
    for s in c["scores"][-3:]:
        print(f"  평가 {s['at']}: {s['total']:g}/{s['max']:g}  " +
              ", ".join(f"{k} {v:g}" for k, v in s["items"].items()) +
              (f"  — {s['note']}" if s.get("note") else ""))


def cmd_show(db, a):
    show(db.get(a.id))


def cmd_check(db, a):
    c = db.get(a.id)
    for n in a.nums:
        if not 1 <= n <= len(c["docs"]):
            sys.exit(f"서류 번호 범위 밖: {n}")
        c["docs"][n - 1]["done"] = not a.undo
    db.save()
    d, n = docs_progress(c)
    print(f"서류 {d}/{n} 완료")
    if d == n and c["status"] not in DONE:
        print("→ 서류 모두 준비됨. 최종 점검 후 제출하세요.")


def cmd_status(db, a):
    c = db.get(a.id)
    c["status"] = a.status
    if a.receipt:
        c["receipt"] = a.receipt
    if a.status == "submitted":
        c["submitted_at"] = fmt_dt(now())
        d, n = docs_progress(c)
        if d < n:
            print(f"⚠ 체크 안 된 서류가 {n - d}개 있습니다. 실제로 다 냈는지 확인하세요.")
    db.save()
    print(f"{c['name']}: {STATUS_KO[a.status]}")


def cmd_score(db, a):
    c = db.get(a.id)
    items = {}
    for part in filter(None, a.scores.split(",")):
        k, _, v = part.rpartition("=")
        items[k.strip()] = float(v)
    names = {x["name"]: x["points"] for x in c["criteria"]}
    for k in items:
        if names and k not in names:
            print(f"⚠ 등록 안 된 심사 항목: {k}")
        elif k in names and items[k] > names[k]:
            sys.exit(f"{k}: 점수 {items[k]:g} > 배점 {names[k]:g}")
    mx = sum(names.get(k, 0) for k in items) or None
    entry = {"at": fmt_dt(now()), "items": items, "total": sum(items.values()),
             "max": mx or sum(names.values()) or 100, "note": a.note or ""}
    c["scores"].append(entry)
    db.save()
    print(f"평가 기록: {entry['total']:g}/{entry['max']:g}")
    if names:
        weak = sorted((v / names[k], k) for k, v in items.items() if names.get(k))
        if weak:
            print("가장 약한 항목: " + ", ".join(f"{k} ({r:.0%})" for r, k in weak[:2]))


def cmd_milestone(db, a):
    c = db.get(a.id)
    name, _, when = a.spec.partition(":")
    c["milestones"].append({"name": name.strip(), "at": fmt_dt(parse_dt(when))})
    db.save()
    print(f"마일스톤 추가: {name.strip()} {when.strip()}")


def cmd_due(db, a):
    limit = now() + timedelta(days=a.days)
    rows = []
    for c in db.data["contests"]:
        if c["status"] in DONE:
            continue
        dl = deadline(c)
        if now() <= dl <= limit:
            d, n = docs_progress(c)
            warn = "  ⚠ 서류 미완료" if d < n and (dl - now()).days < 3 else ""
            docs = f"서류 {d}/{n}" if n else "서류 미등록"
            rows.append((dl, f"[마감] {dday(dl):<18} {c['name']}  {docs}{warn}"))
        for m in c["milestones"]:
            t = parse_dt(m["at"])
            if now() <= t <= limit:
                rows.append((t, f"[일정] {dday(t):<18} {c['name']} — {m['name']}"))
    if not rows:
        print(f"{a.days}일 내 마감/일정 없음")
    for _, line in sorted(rows):
        print(line)


def ics_escape(s):
    return s.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")


def cmd_ics(db, a):
    stamp = now().astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//hamlog//contest-assistant//KO", "CALSCALE:GREGORIAN"]

    def ev(uid, title, t, desc, alarms):
        u = t.astimezone(timezone.utc)
        L.extend(["BEGIN:VEVENT", f"UID:{uid}@contest-assistant", f"DTSTAMP:{stamp}",
                  f"DTSTART:{u.strftime('%Y%m%dT%H%M%SZ')}",
                  f"DTEND:{(u + timedelta(minutes=30)).strftime('%Y%m%dT%H%M%SZ')}",
                  f"SUMMARY:{ics_escape(title)}", f"DESCRIPTION:{ics_escape(desc)}"])
        for trig in alarms:
            L.extend(["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{ics_escape(title)}",
                      f"TRIGGER:{trig}", "END:VALARM"])
        L.append("END:VEVENT")

    for c in db.data["contests"]:
        if c["status"] == "dropped":
            continue
        docs = "\n".join(f"{'[x]' if d['done'] else '[ ]'} {d['name']}" for d in c["docs"])
        ev(f"{c['id']}-deadline", f"[마감] {c['name']}", deadline(c),
           f"{c.get('url', '')}\n접수: {c.get('method', '')}\n{docs}", ["-P7D", "-P1D", "-PT3H"])
        for i, m in enumerate(c["milestones"]):
            ev(f"{c['id']}-m{i}", f"[공모전] {c['name']} — {m['name']}", parse_dt(m["at"]), "", ["-PT9H"])
    L.append("END:VCALENDAR")
    Path(a.out).write_text("\r\n".join(L) + "\r\n", "utf-8")
    print(f"캘린더 파일: {a.out} (구글/애플 캘린더에서 가져오기)")


def cmd_dashboard(db, a):
    e = html.escape
    cards = []
    for c in sorted(db.data["contests"], key=deadline):
        dl = deadline(c)
        d, n = docs_progress(c)
        days = (dl.date() - now().date()).days
        urgency = "done" if c["status"] in DONE else "late" if dl < now() else "hot" if days <= 3 else "warm" if days <= 7 else "ok"
        docs = "".join(f"<li class='{'y' if x['done'] else 'n'}'>{e(x['name'])}</li>" for x in c["docs"])
        ms = "".join(f"<li>{e(m['at'])} · {e(m['name'])}</li>" for m in sorted(c["milestones"], key=lambda m: m["at"]))
        sc = ""
        if c["scores"]:
            s = c["scores"][-1]
            sc = f"<p class='score'>자체 평가 <b>{s['total']:g}</b>/{s['max']:g}</p>"
        pct = int(100 * d / n) if n else 0
        link = f"<a href='{e(c['url'])}' target='_blank'>요강</a>" if c.get("url") else ""
        cards.append(f"""<div class='card {urgency}'><div class='top'><span class='dd'>{e(dday(dl))}</span>
<span class='st'>{STATUS_KO[c['status']]}</span></div><h2>{e(c['name'])}</h2>
<p class='meta'>마감 {e(c['deadline'])} KST · {e(c.get('method', ''))} {link}</p>
<div class='bar'><i style='width:{pct}%'></i></div><p class='meta'>서류 {d}/{n}</p>
<ul class='docs'>{docs}</ul>{'<ul class=ms>' + ms + '</ul>' if ms else ''}{sc}</div>""")
    page = f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>공모전 대시보드</title><style>
body{{font-family:-apple-system,'Pretendard','Apple SD Gothic Neo','Noto Sans KR',sans-serif;background:#0f1115;color:#e7e9ee;margin:0;padding:28px}}
h1{{font-size:22px;margin:0 0 4px}} .sub{{color:#8a90a0;margin:0 0 22px;font-size:13px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px}}
.card{{background:#181b22;border-radius:12px;padding:18px;border-left:5px solid #3b82f6}}
.card.warm{{border-color:#f59e0b}} .card.hot{{border-color:#ef4444}} .card.late,.card.done{{opacity:.55;border-color:#555}}
.top{{display:flex;justify-content:space-between;align-items:center}} .dd{{font-weight:800;font-size:20px}}
.hot .dd{{color:#f87171}} .warm .dd{{color:#fbbf24}} .st{{font-size:12px;background:#262a33;padding:3px 9px;border-radius:99px}}
h2{{font-size:16px;margin:10px 0 4px}} .meta{{color:#8a90a0;font-size:12px;margin:4px 0}} a{{color:#93c5fd}}
.bar{{height:6px;background:#262a33;border-radius:9px;overflow:hidden;margin-top:10px}} .bar i{{display:block;height:100%;background:#22c55e}}
ul{{padding-left:0;list-style:none;font-size:13px;margin:8px 0}} .docs li::before{{content:'☐ ';color:#8a90a0}} .docs li.y{{color:#8a90a0;text-decoration:line-through}}
.docs li.y::before{{content:'☑ ';color:#22c55e}} .ms li{{color:#c4c8d2;font-size:12px}} .score b{{font-size:18px;color:#a5b4fc}}
</style></head><body><h1>공모전 대시보드</h1><p class="sub">기준 시각 {fmt_dt(now())} KST</p>
<div class="grid">{''.join(cards) or '<p>등록된 공모전이 없습니다.</p>'}</div></body></html>"""
    Path(a.out).write_text(page, "utf-8")
    print(f"대시보드: {a.out}")


def cmd_remove(db, a):
    c = db.get(a.id)
    db.data["contests"].remove(c)
    db.save()
    print(f"삭제: {c['name']}")


def main():
    p = argparse.ArgumentParser(description="공모전 트래커")
    p.add_argument("--db", default="contests.json")
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("add"); s.add_argument("--id", required=True); s.add_argument("--name", required=True)
    s.add_argument("--deadline", required=True); s.add_argument("--url"); s.add_argument("--method")
    s.add_argument("--criteria"); s.add_argument("--docs"); s.add_argument("--memo")
    s.add_argument("--milestone", action="append")
    s = sp.add_parser("list"); s.add_argument("--all", action="store_true")
    s = sp.add_parser("show"); s.add_argument("id")
    s = sp.add_parser("check"); s.add_argument("id"); s.add_argument("nums", type=int, nargs="+"); s.add_argument("--undo", action="store_true")
    s = sp.add_parser("status"); s.add_argument("id"); s.add_argument("status", choices=STATUSES); s.add_argument("--receipt")
    s = sp.add_parser("score"); s.add_argument("id"); s.add_argument("scores"); s.add_argument("--note")
    s = sp.add_parser("milestone"); s.add_argument("id"); s.add_argument("spec")
    s = sp.add_parser("due"); s.add_argument("--days", type=int, default=7)
    s = sp.add_parser("ics"); s.add_argument("--out", default="contests.ics")
    s = sp.add_parser("dashboard"); s.add_argument("--out", default="공모전_대시보드.html")
    s = sp.add_parser("remove"); s.add_argument("id")
    a = p.parse_args()
    db = DB(a.db)
    globals()["cmd_" + a.cmd](db, a)


if __name__ == "__main__":
    main()
