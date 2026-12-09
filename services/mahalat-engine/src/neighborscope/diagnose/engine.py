"""تشخیص و تجویز rule-based (بخش ۲۰ و ۳۶ سند).

گلوگاه زنجیره → خانواده مداخله؛ امتیاز اولویت P و P_eq؛ هفت فیلتر عدممداخله؛ فرضیههای رقیب با
سیگنالهای موافق/مخالف؛ کارت تصمیم ۱۲جزئی. زبان: «یافته»، «فرضیه»، «پیشنهاد آزمون» — نه حکم علّی.
"""
from __future__ import annotations

from datetime import timedelta

import numpy as np

from ..core.records import period_end

LEVERAGE = {"C->A": 1.0, "A->U": 0.8, "U->E": 0.6, "E->O": 0.4, "C_low": 1.0}
TRANS_FA = {"C->A": "ظرفیت → دسترسی", "A->U": "دسترسی → استفاده", "U->E": "استفاده → تجربه",
            "E->O": "تجربه → پیامد", "C_low": "کمبود ظرفیت"}


def ref_value(ref: str, obs_map: dict, aux: dict):
    if ref.startswith("aux:"):
        a = aux.get(ref[4:])
        return None if not a else a.get("std")
    o = obs_map.get(ref)
    return None if o is None or o.status != "computed" else o.value_standardized


def eval_hypotheses(hyps: list, obs_map: dict, aux: dict) -> list:
    out = []
    for h in hyps:
        sup, ag, unt, det = 0, 0, 0, []
        for s in h.get("signals", []):
            v = ref_value(s["ref"], obs_map, aux)
            if v is None:
                unt += 1
                det.append({"ref": s["ref"], "result": "untested"})
                continue
            ok = v < s["value"] if s["cond"] == "lt" else v > s["value"]
            sup += ok
            ag += not ok
            det.append({"ref": s["ref"], "value": v, "result": "supports" if ok else "against"})
        out.append({"id": h["id"], "text_fa": h["text_fa"], "support": int(sup), "against": int(ag),
                    "untested": unt, "signals": det})
    return sorted(out, key=lambda x: (-(x["support"] - x["against"]), x["untested"], x["id"]))


def pop_affected(members: list, obs_map: dict, frame) -> float | None:
    if frame is None:
        return None
    w = np.asarray(frame.pop_w, dtype=float)
    shares = []
    for ref in members:
        o = obs_map.get(ref)
        hs = None if o is None else (o.components or {}).get("hex_score")
        if hs:
            s = np.asarray([np.nan if v is None else v for v in hs], dtype=float)
            m = np.isfinite(s)
            if m.any() and w[m].sum() > 0:
                shares.append(float(w[m & (s < 40)].sum() / w[m].sum()))
    return None if not shares else float(np.mean(shares))


def non_intervention_filters(fam: dict, evidence: int, need: int, obs_map: dict, eq_unequal: list,
                             members: list) -> list:
    e4 = ref_value("E4", obs_map, {})
    f = []
    if fam.get("physical"):
        f.append({"filter": "displacement", "result": "unknown_check_required" if e4 is None else
                  ("risk" if e4 < 40 else "pass"),
                  "note_fa": "بار هزینه مسکن بالا: خطر رانده شدن ساکنان پس از ارتقای کالبدی" if e4 is not None and e4 < 40 else None})
    else:
        f.append({"filter": "displacement", "result": "pass"})
    f.append({"filter": "labeling", "result": "pass_with_framing", "note_fa": "نسخه عمومی راهحلمحور و بدون رتبه"})
    rv = fam.get("reversibility", "medium")
    f.append({"filter": "reversibility", "result": {"high": "pass", "medium": "caution"}.get(rv, "risk")})
    rel = [u for u in eq_unequal if u["ref"] in members]
    f.append({"filter": "equity", "result": "target_disadvantaged_group_required" if rel else "pass",
              "groups": rel or None})
    f.append({"filter": "maintenance", "result": "plan_required" if fam.get("maintenance_required") else "pass"})
    f.append({"filter": "institutional_conflict", "result": "single_owner_required" if len(fam.get("owners", [])) > 1 else "pass"})
    f.append({"filter": "insufficient_evidence", "result": "pass" if evidence >= need else "fail",
              "note_fa": None if evidence >= need else f"سطح شواهد {evidence} کمتر از سطح لازم {need} برای این هزینه"})
    return f


def diagnose(chains: dict, observations: list, aux: dict, equity: dict, frame, lib: dict) -> list:
    obs_map = {o.indicator_id: o for o in observations}
    W = lib["weights"]
    beta = lib["beta_equity"]
    out = []
    for dom, ch in chains.items():
        pat = ch.get("pattern")
        if not pat or pat not in lib["families"]:
            continue
        fam = lib["families"][pat]
        if pat == "C_low_A_low":
            trans, sev = "C_low", 1.0 - (ch["links"]["C"]["value"] / 100.0)
            gap_ci = None
            low_link = "C"
            evidence = ch["links"]["C"]["tier"]
        else:
            trans = ch["main_bottleneck"]
            g = next(x for x in ch["gaps"] if x["transition"] == trans)
            sev, gap_ci, evidence = g["gap"], g["ci"], g["evidence_tier"]
            low_link = trans.split("->")[1]
        members = (ch["links"].get(low_link) or {}).get("members", [])
        pa = pop_affected(members, obs_map, frame)
        unequal = [u for u in equity.get("unequal", []) if u["ref"] in members]
        eqp = max([u["eg"] / 100.0 for u in unequal], default=0.0)
        feas = fam.get("feasibility", 0.5)
        P = (W["severity"] * min(1.0, sev) + W["population"] * (0.5 if pa is None else pa)
             + W["leverage"] * LEVERAGE.get(trans, 0.5) + W["feasibility"] * feas)
        P_eq = P * (1 + beta * eqp)
        need = lib["evidence_required"].get(fam["cost_band"], 2)
        filters = non_intervention_filters(fam, evidence, need, obs_map, equity.get("unequal", []), members)
        key = f"{dom}:{trans}"
        hyps = eval_hypotheses(lib["hypotheses"].get(key) or [lib["default_hypothesis"]], obs_map, aux)
        action = "pilot" if evidence >= need else "field_audit_first"
        queue = "needs_authority_resources" if feas < 0.3 else "actionable"
        out.append({"diagnosis_id": None, "domain": dom, "domain_fa": ch["name_fa"], "pattern": pat,
                    "chain_break": trans, "chain_break_fa": TRANS_FA.get(trans, trans), "severity": round(sev, 3),
                    "gap_ci": gap_ci, "verdict": ch["verdict"], "population_affected_share": None if pa is None else round(pa, 3),
                    "equity": unequal, "evidence_level": evidence, "evidence_required": need,
                    "priority": {"P": round(P, 3), "P_eq": round(P_eq, 3), "equity_penalty": round(eqp, 3),
                                 "components": {"severity": round(min(1.0, sev), 3), "population": pa,
                                                "leverage": LEVERAGE.get(trans, 0.5), "feasibility": feas}},
                    "hypotheses": hyps, "family_key": pat, "family": fam, "action_mode": action, "queue": queue,
                    "filters": filters, "members_low_link": members})
    out.sort(key=lambda d: -d["priority"]["P_eq"])
    for i, d in enumerate(out, 1):
        d["diagnosis_id"] = f"D-{i:02d}-{d['domain']}"
    return out


def decision_cards(diagnoses: list, hood, period: str, lib: dict, frame, top: int = 3) -> list:
    cards = []
    review = (period_end(period) + timedelta(days=90)).isoformat()
    for d in diagnoses[:top]:
        fam = d["family"]
        h0 = d["hypotheses"][0] if d["hypotheses"] else None
        mode_fa = ("پایلوت سبک و برگشتپذیر" if d["action_mode"] == "pilot"
                   else "ابتدا ممیزی میدانی هدفمند؛ اقدام اجرایی پس از ارتقای سطح شواهد")
        if d["chain_break"] == "C_low":
            prob = (f"یافته: در دامنه {d['domain_fa']}، ظرفیت (C) و دسترسی (A) هر دو پایینتر از آستانهاند؛ "
                    f"کمبود ظرفیت {round(100 * d['severity'])}٪ نسبت به سقف مقیاس.")
        else:
            prob = (f"یافته: در دامنه {d['domain_fa']}، گذار {d['chain_break_fa']} شکاف نسبی "
                    f"{round(100 * d['severity'])}٪ دارد ({d['verdict']}).")
        cards.append({
            "diagnosis_id": d["diagnosis_id"],
            "1_problem": prob,
            "2_address": {"neighborhood": hood.name_fa, "domain": d["domain_fa"], "period": period,
                          "groups": [u["group"] + ":" + u["disadvantaged"] for u in d["equity"]] or None},
            "3_chain_break": d["chain_break"],
            "4_severity": {"gap": d["severity"], "ci": d["gap_ci"], "peer_rank": None},
            "5_population_affected": d["population_affected_share"],
            "6_equity": d["equity"] or "حکم نابرابری صادر نشد (یا داده گروهی کافی نیست)",
            "7_evidence_level": {"level": d["evidence_level"], "required_for_cost": d["evidence_required"],
                                 "reason_fa": "حداقل سطح اتکای دو حلقه گذار"},
            "8_hypotheses": [{"id": h["id"], "text_fa": "فرضیه: " + h["text_fa"], "support": h["support"],
                              "against": h["against"], "untested": h["untested"]} for h in d["hypotheses"][:4]],
            "9_intervention": {"family_fa": fam["name_fa"], "examples": fam["examples"], "cost_band": fam["cost_band"],
                               "reversibility": fam["reversibility"], "mode_fa": mode_fa, "queue": d["queue"]},
            "10_test_design": {"design": fam["pilot_design"], "baseline_weeks": 2,
                               "comparison": "۲ محله/فضای همتای مشابه بدون مداخله", "target_indicators": d["members_low_link"]},
            "11_stop_rules": lib["stop_rules"].get(d["pattern"], []),
            "12_owner_and_time": {"owners": fam["owners"], "review_date": review,
                                  "note_fa": "مالک واحد اجرا باید پیش از شروع تعیین شود" if len(fam["owners"]) > 1 else None},
            "filters": d["filters"],
            "tone_rule_fa": "این کارت فرضیه و پیشنهاد آزمون است، نه اثبات علّی.",
        })
    return cards
