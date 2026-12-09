"""رندر HTML راست‌به‌چپ و خودبسنده کارت محله."""
from __future__ import annotations

import html

CAP_ORDER = "HSEPNCGR"
TIER_FA = {0: "۰ فرضیه/بی‌داده", 1: "۱ پروکسی", 2: "۲ قابل‌اتکا بدون میدان", 3: "۳ کالیبره میدانی"}


def _fa(x):
    if x is None:
        return "—"
    if isinstance(x, float):
        x = f"{x:.2f}" if abs(x) < 10 else f"{x:.1f}"
    return str(x).translate(str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫"))


def _bar(row):
    v = row.get("value_standardized")
    if v is None:
        return '<div class="bar empty"></div>'
    lo, hi = row.get("std_ci") or (None, None)
    ci = "" if lo is None else f'<span class="ci" style="right:{lo}%;width:{max(hi - lo, .5)}%"></span>'
    return f'<div class="bar"><span class="fill" style="width:{v}%"></span>{ci}</div>'


def _kv_box(x, lab):
    e = html.escape
    if not x:
        return ""
    if x.get("label"):
        txt = e(str(x["label"])) + (f" (ΔQ={_fa(x.get('dQ'))})" if x.get("dQ") is not None else "")
    elif x.get("value") is None:
        txt = "سکوت: " + e(str(x.get("reason") or "—"))
    else:
        ci = x.get("ci")
        txt = _fa(x["value"]) + ("" if not ci else f" <small>[{_fa(ci[0])}–{_fa(ci[1])}]</small>")
    return f"<div class='box'><b>{lab}</b><br>{txt}</div>"


def _extra_sections(card: dict) -> str:
    e = html.escape
    out = []
    k = card.get("kqt") or {}
    if k:
        out.append("<div class='grid'>" + _kv_box(k.get("K"), "ظرفیت K") + _kv_box(k.get("Q"), "کیفیت محققشده Q")
                   + _kv_box(k.get("T"), "توان تبدیل T") + _kv_box(k.get("R"), "توان بازتولید R") + "</div>")
    ch = card.get("domain_chains") or {}
    if ch:
        trs = []
        for dom, c in ch.items():
            cells = "".join("<td>" + ("—" if not c["links"].get(L) else _fa(c["links"][L]["value"])) + "</td>" for L in "CAUEO")
            gap = "" if c.get("main_gap") is None else _fa(round(100 * c["main_gap"])) + "٪"
            trs.append(f"<tr><td>{e(c['name_fa'])}</td>{cells}<td>{e(str(c.get('main_bottleneck') or '—'))} {gap}</td>"
                       f"<td>{e(c['verdict'])}</td></tr>")
        out.append("<section><h3>زنجیره دامنهای C→A→U→E→O</h3><table><thead><tr><th>دامنه</th><th>C ظرفیت</th>"
                   "<th>A دسترسی</th><th>U استفاده</th><th>E تجربه</th><th>O پیامد</th><th>گلوگاه</th><th>حکم</th></tr>"
                   "</thead><tbody>" + "".join(trs) + "</tbody></table><small>انتظار خام تا تشکیل مدل همتا؛ «—» یعنی "
                   "حلقه اندازهگیرینشده.</small></section>")
    for dc in card.get("decision_cards") or []:
        hy = "".join(f"<li>{e(h['text_fa'])} <small>(موافق {_fa(h['support'])}، مخالف {_fa(h['against'])}، "
                     f"آزمودهنشده {_fa(h['untested'])})</small></li>" for h in dc["8_hypotheses"])
        fl = "".join(f"<li>{e(f['filter'])}: {e(str(f['result']))}</li>" for f in dc["filters"])
        iv = dc["9_intervention"]
        sr = "".join(f"<li>{e(x)}</li>" for x in dc["11_stop_rules"])
        ev = dc["7_evidence_level"]
        ow = dc["12_owner_and_time"]
        out.append("<section class='box'><h3>کارت تصمیم " + e(dc["diagnosis_id"]) + "</h3>"
                   + f"<p><b>۱. مسئله:</b> {e(dc['1_problem'])}</p>"
                   + f"<p><b>۴. شدت:</b> {_fa(dc['4_severity']['gap'])} · <b>۵. جمعیت متأثر:</b> "
                   + f"{_fa(dc['5_population_affected'])} · <b>۷. سطح شواهد:</b> {_fa(ev['level'])} "
                   + f"(لازم: {_fa(ev['required_for_cost'])})</p>"
                   + f"<p><b>۸. فرضیهها:</b></p><ul>{hy}</ul>"
                   + f"<p><b>۹. مداخله:</b> {e(iv['family_fa'])} — {e('، '.join(iv['examples']))} · هزینه "
                   + f"{e(iv['cost_band'])} · {e(iv['mode_fa'])}</p>"
                   + f"<p><b>۱۰. طرح آزمون:</b> {e(dc['10_test_design']['design'])} · <b>۱۲. مالک:</b> "
                   + f"{e('، '.join(ow['owners']))} · بازبینی {e(ow['review_date'])}</p>"
                   + f"<p><b>۱۱. قواعد توقف:</b></p><ul>{sr}</ul><p><b>فیلترهای عدممداخله:</b></p><ul>{fl}</ul>"
                   + f"<small>{e(dc['tone_rule_fa'])}</small></section>")
    if card.get("conflicts") is not None:
        cf = [c for c in card["conflicts"] if c["type"] != "convergent"]
        li = "".join(f"<li>{e(c['a'])} ↔ {e(c['b'])}: اختلاف {_fa(c['diff'])} — {e(c.get('note_fa') or '')}</li>" for c in cf)
        out.append(f"<section class='box'><h3>تناقضهای ثبتشده در گراف شواهد ({_fa(len(cf))})</h3><ul>"
                   + (li or "<li>تناقض باز ندارد</li>") + "</ul></section>")
    bs = card.get("boundary_sensitivity")
    if bs:
        out.append(f"<section class='box'><h3>حساسیت به مرز</h3>شاخصهای حساس (Δ>{_fa(bs['threshold'])}): "
                   f"{e('، '.join(bs['sensitive']) or 'هیچ')}<br><small>{e(bs['message_fa'])}</small></section>")
    cal = card.get("calibration") or {}
    if cal:
        li = "".join(f"<li>{e(k2)}: ρ={_fa(v.get('spearman'))}، n={_fa(v.get('n'))} → {e(v['status'])}</li>"
                     for k2, v in cal.items())
        out.append(f"<section class='box'><h3>کالیبراسیون میدانی</h3><ul>{li}</ul></section>")
    gp = card.get("data_gaps") or []
    if gp:
        li = "".join(f"<li><b>{e(g['indicator_id'])}</b> {e(g['name_fa'])}: "
                     f"{e('؛ '.join(n['need_fa'] for n in g['needs']))}</li>" for g in gp)
        out.append(f"<section class='box'><h3>فهرست شکاف داده ({_fa(len(gp))})</h3><ul>{li}</ul></section>")
    return "".join(out)


def render_card_html(card: dict) -> str:
    e = html.escape
    rows_by_cap = {c: [] for c in CAP_ORDER}
    for r in card["indicators"]:
        rows_by_cap[r["capital"]].append(r)
    sections = []
    for c in CAP_ORDER:
        cap = card["capitals"][c]
        score = "سکوت: شاخص معتبر کافی نیست" if cap["score"] is None else f"{_fa(cap['score'])} از ۱۰۰"
        trs = []
        for r in rows_by_cap[c]:
            st = r["status"]
            cls = {"computed": "ok", "null_quality_block": "block", "suppressed": "block"}.get(st, "nm")
            if st == "computed":
                raw = f"{_fa(r['value_raw'])} <small>{e(r['raw_unit'] or '')}</small>"
                if r.get("raw_ci"):
                    raw += f"<br><small>بازه ۹۵٪: {_fa(r['raw_ci'][0])} تا {_fa(r['raw_ci'][1])}</small>"
                std = _fa(r["value_standardized"])
                detail = f"{e(r['source_flag_fa'])} · اتکا {TIER_FA.get(r['reliability_tier'], r['reliability_tier'])} · امتیاز شواهد {_fa(r['evidence_score'])}"
            else:
                raw, std = "—", "—"
                detail = e(r.get("null_reason_fa") or r.get("status_fa", ""))
            warn = ", ".join(r.get("warnings") or [])
            trs.append(f'''<tr class="{cls}"><td><b>{e(r["indicator_id"])}</b></td><td>{e(r["name_fa"])}</td>
<td>{e(r.get("status_fa", st))}</td><td>{raw}</td><td>{std}{_bar(r)}</td><td>{detail}<div class="warn">{e(warn)}</div></td></tr>''')
        sections.append(f'''<section><h3>سرمایه {e(cap["name_fa"])} ({c}) — {score}
<small>{_fa(cap.get("n_valid", 0))} از {_fa(cap.get("n_total", 0))} شاخص معتبر</small></h3>
<table><thead><tr><th>کد</th><th>شاخص</th><th>وضعیت</th><th>مقدار خام</th><th>استاندارد ۰–۱۰۰</th><th>منشأ / اتکا / هشدار</th></tr></thead>
<tbody>{"".join(trs)}</tbody></table></section>''')
    h = card["data_health"]
    dims = "".join(f"<li>{e(k)}: {_fa(round(v * 100, 1))}٪</li>" for k, v in h["dimensions"].items())
    au = card["allowed_use"]
    allowed = "".join(f"<li class={'yes' if v else 'no'}>{e(k)}: {'مجاز' if v else 'غیرمجاز'}</li>"
                      for k, v in au.items() if isinstance(v, bool))
    src = "".join(f"<li>{e(k)}: {'موفق' if v['ok'] else 'ناموفق — ' + e(str(v.get('error', '')))}</li>"
                  for k, v in card["sources"].items())
    gw = "".join(f"<li>{e(x)}</li>" for x in card.get("global_warnings", []))
    return f'''<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>کارت محله {e(card["hood"]["name_fa"])}</title>
<style>
body{{font-family:Vazirmatn,Tahoma,sans-serif;margin:24px;color:#1d2433;background:#f7f8fa;line-height:1.7}}
h1{{margin:0}} h3{{margin:18px 0 6px}} h3 small{{font-weight:normal;color:#667}}
.box{{background:#fff;border:1px solid #e3e6ec;border-radius:10px;padding:14px 18px;margin:12px 0}}
table{{width:100%;border-collapse:collapse;background:#fff;font-size:13px}}
th,td{{border-bottom:1px solid #eceff4;padding:6px 8px;text-align:right;vertical-align:top}}
tr.nm td{{color:#8a93a3}} tr.block td{{color:#a15c00}}
.bar{{position:relative;height:6px;background:#eceff4;border-radius:3px;margin-top:4px;width:120px}}
.bar .fill{{position:absolute;right:0;top:0;bottom:0;background:#3c7be0;border-radius:3px}}
.bar .ci{{position:absolute;top:-3px;height:12px;border:1px solid #1d2433;border-top:0;border-bottom:0}}
.bar.empty{{background:repeating-linear-gradient(45deg,#eceff4,#eceff4 4px,#fff 4px,#fff 8px)}}
.warn{{font-size:11px;color:#98a0ad;direction:ltr;text-align:left}}
li.no{{color:#b3261e}} li.yes{{color:#1b7f3b}} .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}}
</style></head><body>
<h1>کارت شاخص محله: {e(card["hood"]["name_fa"])}</h1>
<div>دوره {e(card["period"])} · شناسه تحلیل <code>{e(card["analysis_id"])}</code> · {e(card["pipeline_version"])} · سطح دسترسی {_fa(card["access_level"])}</div>
<div class="box"><b>خلاصه:</b> {e(card["summary_fa"])}</div>
<div class="grid">
<div class="box"><b>سلامت داده: {_fa(h["score"])} از ۱۰۰</b><br>{e(h["verdict_fa"])}<ul>{dims}</ul></div>
<div class="box"><b>مجوز استفاده</b><ul>{allowed}</ul><small>{e(au.get("note_fa", ""))}</small></div>
<div class="box"><b>منابع</b><ul>{src}</ul><b>هشدارهای کلی</b><ul>{gw}</ul>
<small>مرز: {e(str(card["hood"].get("boundary_source")))} · اعتماد مرز {_fa(card["hood"].get("boundary_confidence"))} · مساحت {_fa(card["hood"].get("area_ha"))} هکتار · {_fa(card["hood"].get("n_hex"))} هگز</small></div>
</div>
{_extra_sections(card)}
{"".join(sections)}
<p style="color:#667;font-size:12px">اصل حق سکوت: شاخص بدون منبع معتبر «اندازه‌گیری‌نشده» می‌ماند و با عدد فرضی پر نمی‌شود. مرزهای مرجع استانداردسازی در فاز ۰ موقت‌اند.</p>
</body></html>'''
