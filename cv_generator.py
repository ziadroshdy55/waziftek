from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
DATA_FILE = ROOT_DIR / "data" / "master_cv.json"
OUTPUT_DIR = ROOT_DIR / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from cv_schema import MasterCV

_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")

LABELS: Dict[str, Dict[str, str]] = {
    "ar": {
        "toolbar": "وظيفتك — معاينة السيرة الذاتية",
        "print": "طباعة / حفظ PDF",
        "contact": "بيانات التواصل",
        "email": "البريد",
        "phone": "الهاتف",
        "location": "الموقع",
        "languages": "اللغات",
        "readiness": "جاهزية سوق مصر",
        "availability": "الإتاحة",
        "military": "التجنيد",
        "license": "القيادة / التنقل",
        "score": "جاهزية الملف",
        "summary": "نبذة مهنية",
        "experience": "الخبرات العملية",
        "projects": "المشاريع والأعمال",
        "skills": "المهارات والأدلة",
        "certifications": "الشهادات والدورات",
        "education": "التعليم والمؤهلات",
        "ats_title": "ملاحظات تحسين ATS",
    },
    "en": {
        "toolbar": "Waziftak — Resume Preview",
        "print": "Print / Save PDF",
        "contact": "Contact",
        "email": "Email",
        "phone": "Phone",
        "location": "Location",
        "languages": "Languages",
        "readiness": "Egypt Readiness",
        "availability": "Availability",
        "military": "Military Status",
        "license": "License / Mobility",
        "score": "Profile Readiness",
        "summary": "Summary",
        "experience": "Experience",
        "projects": "Projects",
        "skills": "Skills & Evidence",
        "certifications": "Certifications",
        "education": "Education",
        "ats_title": "ATS Optimization Hints",
    },
}

TEMPLATE_HTML = """<!doctype html>
<html lang="__LANG__" dir="__DIR__">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>CV - __FULL_NAME__</title>
  <style>
    :root { --navy: #0b1f3a; --navy-2: #13315c; --accent: #0284c7; --line: #e2e8f0; --bg: #eef2f7; }
    * { box-sizing: border-box; }
    body { margin: 0; padding: 24px; background: var(--bg); color: #0f172a; font-family: "Cairo", "Segoe UI", Tahoma, sans-serif; }
    .ltr { direction: ltr; unicode-bidi: isolate; }
    .toolbar { max-width: 980px; margin: 0 auto 14px; display: flex; justify-content: space-between; align-items: center; }
    .btn-print { background: var(--navy); color: #fff; border: 0; padding: 10px 18px; border-radius: 8px; font-weight: 700; cursor: pointer; }
    .ats-box { max-width: 980px; margin: 0 auto 14px; background: #fffbeb; border: 1px solid #fcd34d; color: #78350f; border-radius: 12px; padding: 12px 16px; font-size: 13px; }
    .sheet { max-width: 980px; margin: 0 auto; background: #fff; border-radius: 14px; overflow: hidden; display: grid; grid-template-columns: 275px 1fr; box-shadow: 0 20px 50px rgba(11,31,58,0.12); }
    .side { background: linear-gradient(180deg, var(--navy), var(--navy-2)); color: #f8fafc; padding: 28px 22px; }
    .main { padding: 30px 34px; }
    .sec { margin-bottom: 20px; break-inside: avoid; }
    .card { border: 1px solid var(--line); border-radius: 10px; padding: 11px 14px; margin-bottom: 9px; }
    .meter-bar { height: 7px; border-radius: 999px; background: rgba(255,255,255,0.18); overflow: hidden; margin-top: 6px; }
    .meter-bar > i { display: block; height: 100%; width: __SCORE__%; background: #38bdf8; }
    @media (max-width: 820px) { .sheet { grid-template-columns: 1fr; } }
    @page { size: A4; margin: 10mm; }
    @media print { .toolbar, .ats-box { display: none; } body { background: #fff; padding: 0; } }
  </style>
</head>
<body>
  <div class="toolbar"><strong>__TOOLBAR__</strong><button class="btn-print" onclick="window.print()">__PRINT__</button></div>
  __ATS_BANNER__
  <div class="sheet">
    <aside class="side">
      <h2>__CONTACT_LBL__</h2>
      __CONTACT_ROWS__
      <h2>__LANGS_LBL__</h2>
      <div>__LANGS_HTML__</div>
      __READINESS_HTML__
      <div style="margin-top:18px;">__SCORE_LBL__: <strong>__SCORE__%</strong><div class="meter-bar"><i></i></div></div>
    </aside>
    <main class="main">
      <header style="border-bottom:2px solid var(--line);padding-bottom:14px;margin-bottom:18px;">
        <h1 style="margin:0;">__FULL_NAME_BIDI__</h1>
        <div style="color:var(--accent);font-weight:700;margin-top:4px;">__ROLE_BIDI__</div>
      </header>
      __SUMMARY_HTML__
      __ORDERED_SECTIONS__
    </main>
  </div>
</body>
</html>
"""


def load_master_cv(path: Path = DATA_FILE) -> MasterCV:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return MasterCV.model_validate(raw)


def detect_dir(text: str) -> str:
    if not text:
        return "ltr"
    return "rtl" if len(_ARABIC_RE.findall(text)) > len(re.findall(r"[A-Za-z]", text)) else "ltr"


def bidi(text: str) -> str:
    d = detect_dir(text or "")
    return f'<span dir="{d}" style="unicode-bidi:isolate;">{html.escape(text or "")}</span>'


def ats_tips(cv: MasterCV, lang: str = "en") -> List[str]:
    tips: List[str] = []
    is_ar = lang == "ar"
    if len((cv.summary or "").strip()) < 60:
        tips.append("الملخص قصير؛ أضف نطاق عملك وأبرز أثر رقمي." if is_ar else "Summary is short; add scope and measurable impact.")
    if cv.skills and sum(1 for s in cv.skills if s.evidence) == 0:
        tips.append("أضف أرقاماً أو نتائج لـ 2 على الأقل من المهارات." if is_ar else "Add numbers or outcomes to at least two skills.")
    if not cv.experiences and not cv.projects:
        tips.append("أضف خبرة عملية أو مشروعاً واحداً على الأقل." if is_ar else "Add at least one experience entry or project.")
    return tips


def _is_tech_role(role_text: str) -> bool:
    t = (role_text or "").lower()
    return any(k in t for k in ("engineer", "developer", "data", "ai", "ml", "software", "devops", "analyst", "مبرمج", "بيانات", "ذكاء"))


def generate_cv_html(cv: MasterCV, target_role: Optional[str] = None, lang: Optional[str] = None) -> str:
    esc = html.escape
    role_title = (target_role or "").strip() or (cv.headline or "").strip() or "Professional Profile"
    report = cv.completeness_report()
    sample = " ".join([cv.summary or "", role_title, " ".join(s.name for s in cv.skills)])
    chosen_lang = lang if lang in ("ar", "en") else ("ar" if detect_dir(sample) == "rtl" else "en")
    page_dir = "rtl" if chosen_lang == "ar" else "ltr"
    lbl = LABELS[chosen_lang]
    tips = ats_tips(cv, chosen_lang)

    contact_rows = [
        x for x in [
            f'<div>{lbl["email"]}: <span class="ltr">{esc(cv.contact.email)}</span></div>' if cv.contact.email else "",
            f'<div>{lbl["phone"]}: <span class="ltr">{esc(cv.contact.phone)}</span></div>' if cv.contact.phone else "",
            f'<div>{lbl["location"]}: {bidi(cv.contact.city_egypt)}</div>' if cv.contact.city_egypt else "",
        ] if x
    ]
    readiness_rows = [
        x for x in [
            f'<div>{lbl["availability"]}: {bidi(cv.readiness.availability)}</div>' if cv.readiness.availability else "",
            f'<div>{lbl["military"]}: {bidi(cv.readiness.military_status)}</div>' if cv.readiness.military_status else "",
            f'<div>{lbl["license"]}: {bidi(cv.readiness.driving_license)}</div>' if cv.readiness.driving_license else "",
        ] if x
    ]
    langs_html = " • ".join(bidi(l) for l in (cv.languages or ["Arabic", "English"]))

    skills_cards = "".join(
        '<div class="card"><strong>' + bidi(s.name) + "</strong> — " + bidi(s.category)
        + ("<div>" + bidi(s.evidence[0].metric_or_outcome) + "</div>" if (s.evidence and s.evidence[0].metric_or_outcome) else "")
        + "</div>"
        for s in cv.skills
    )
    exp_cards = "".join(
        '<div class="card"><strong>' + bidi(e.role) + " — " + bidi(e.company) + "</strong>"
        + ("<div>" + bidi(e.period) + "</div>" if e.period else "")
        + ("<div>" + bidi(e.highlights) + "</div>" if e.highlights else "")
        + "</div>"
        for e in cv.experiences
    )
    proj_cards = "".join(
        '<div class="card"><strong>' + bidi(p.title) + "</strong> (" + bidi(p.role) + ")<div>" + bidi(p.summary) + "</div></div>"
        for p in cv.projects
    )
    certs_cards = "".join(
        '<div class="card"><strong>' + bidi(c.name) + "</strong> — " + bidi(c.issuer or "") + "</div>"
        for c in cv.certifications
    )
    edu_cards = "".join(
        '<div class="card"><strong>' + bidi(ed.institution) + "</strong> — " + bidi(ed.degree) + "</div>"
        for ed in cv.education
    )

    sec_skills = f'<section class="sec"><h2>{lbl["skills"]}</h2>{skills_cards or "-"}</section>'
    sec_proj = f'<section class="sec"><h2>{lbl["projects"]}</h2>{proj_cards}</section>' if proj_cards else ""
    sec_exp = f'<section class="sec"><h2>{lbl["experience"]}</h2>{exp_cards}</section>' if exp_cards else ""
    sec_certs = f'<section class="sec"><h2>{lbl["certifications"]}</h2>{certs_cards}</section>' if certs_cards else ""
    sec_edu = f'<section class="sec"><h2>{lbl["education"]}</h2>{edu_cards or "-"}</section>'

    ordered = [sec_skills, sec_proj, sec_exp, sec_certs, sec_edu] if _is_tech_role(role_title) else [sec_exp, sec_skills, sec_proj, sec_certs, sec_edu]
    ats_banner = (
        f'<div class="ats-box"><strong>{lbl["ats_title"]}:</strong><ul>'
        + "".join(f"<li>{esc(t)}</li>" for t in tips)
        + "</ul></div>"
    ) if tips else ""
    summary_block = f'<section class="sec"><h2>{lbl["summary"]}</h2><p>{bidi(cv.summary)}</p></section>' if cv.summary else ""

    rendered = TEMPLATE_HTML
    replacements = {
        "__LANG__": chosen_lang,
        "__DIR__": page_dir,
        "__FULL_NAME__": esc(cv.contact.full_name),
        "__SCORE__": str(report["completeness_score"]),
        "__TOOLBAR__": lbl["toolbar"],
        "__PRINT__": lbl["print"],
        "__ATS_BANNER__": ats_banner,
        "__CONTACT_LBL__": lbl["contact"],
        "__CONTACT_ROWS__": "".join(contact_rows) or "-",
        "__LANGS_LBL__": lbl["languages"],
        "__LANGS_HTML__": langs_html,
        "__READINESS_HTML__": (f'<h2>{lbl["readiness"]}</h2>' + "".join(readiness_rows)) if readiness_rows else "",
        "__SCORE_LBL__": lbl["score"],
        "__FULL_NAME_BIDI__": bidi(cv.contact.full_name),
        "__ROLE_BIDI__": bidi(role_title),
        "__SUMMARY_HTML__": summary_block,
        "__ORDERED_SECTIONS__": "".join(ordered),
    }
    for k, v in replacements.items():
        rendered = rendered.replace(k, v)
    return rendered


def build_cv(target_role: Optional[str] = None, lang: Optional[str] = None) -> Path:
    cv = load_master_cv()
    out_path = OUTPUT_DIR / "cv_generated.html"
    out_path.write_text(generate_cv_html(cv, target_role=target_role, lang=lang), encoding="utf-8")
    return out_path


if __name__ == "__main__":
    role = sys.argv[1] if len(sys.argv) > 1 else None
    lang_arg = sys.argv[2] if len(sys.argv) > 2 else None
    print(f"Generated: {build_cv(target_role=role, lang=lang_arg)}")