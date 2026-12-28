from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
JOBS_FILE = DATA_DIR / "jobs_egypt.json"
CV_FILE = DATA_DIR / "master_cv.json"

SKILL_SYNONYMS: Dict[str, List[str]] = {
    "python": ["python", "pandas", "numpy", "fastapi", "flask", "django", "automation"],
    "sql": ["sql", "postgresql", "mysql", "sqlite", "tsql", "etl", "bigquery"],
    "power bi": ["power bi", "powerbi", "dax", "bi", "dashboard", "tableau"],
    "excel": ["excel", "spreadsheets", "pivot", "vlookup", "xlookup", "اكسل"],
    "data modeling": ["data modeling", "warehouse", "dimensional", "star schema", "etl"],
    "pharmacy": ["pharmacy", "pharmacist", "صيدلة", "صيدلي", "dispensing", "drug"],
    "clinical": ["clinical", "pharmacovigilance", "patient care", "إكلينيك", "medical"],
    "autocad": ["autocad", "cad", "revit", "bim", "drawing", "2d", "3d"],
    "hse": ["hse", "osha", "safety", "iso 45001", "سلامة", "صحة مهنية"],
    "accounting": ["accounting", "accountant", "bookkeeping", "ifrs", "gaap", "محاسبة", "محاسب"],
    "erp": ["erp", "sap", "odoo", "oracle erp", "dynamics"],
    "taxation": ["tax", "taxation", "vat", "ضرائب", "audit", "reconciliation"],
    "inventory": ["inventory", "stock", "warehouse", "supply chain", "مخزون", "لوجستيات"],
    "pos": ["pos", "point of sale", "cashier", "كاشير", "retail"],
    "crm": ["crm", "salesforce", "hubspot", "sales", "مبيعات"],
}

ROLE_SYNONYMS: Dict[str, List[str]] = {
    "engineer": ["engineer", "engineering", "architect", "developer", "devops", "sre", "مهندس", "هندسة"],
    "pharmacist": ["pharmacist", "pharmacy", "clinical pharmacist", "صيدلي", "صيدلة"],
    "doctor": ["doctor", "physician", "surgeon", "medical", "طبيب", "طب"],
    "data": ["data", "analyst", "analytics", "scientist", "bi", "بيانات", "تحليل بيانات"],
    "accountant": ["accountant", "accounting", "auditor", "finance", "محاسب", "محاسبة"],
    "sales": ["sales", "account executive", "b2b", "business development", "مبيعات"],
}


def load_master_cv() -> Dict[str, Any]:
    if not CV_FILE.exists():
        return {}
    try:
        data = json.loads(CV_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def evaluate_completeness(cv_data: Dict[str, Any]) -> Dict[str, Any]:
    score = 0
    if (cv_data.get("contact") or {}).get("full_name"):
        score += 20
    if cv_data.get("headline"):
        score += 20
    if cv_data.get("summary"):
        score += 20
    if cv_data.get("skills"):
        score += 20
    if (cv_data.get("preferences") or {}).get("target_roles"):
        score += 20
    return {"completeness_score": score}


def load_jobs() -> List[Dict[str, Any]]:
    if not JOBS_FILE.exists():
        return []
    try:
        data = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_jobs(jobs: List[Dict[str, Any]]) -> None:
    JOBS_FILE.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")


def ensure_jobs_seed() -> List[Dict[str, Any]]:
    jobs = load_jobs()
    if not JOBS_FILE.exists():
        save_jobs(jobs)
    return jobs


def delete_job(job_id: str) -> bool:
    target = str(job_id or "").strip()
    if not target:
        return False
    jobs = load_jobs()
    remaining = [
        j for j in jobs
        if str(j.get("id") or "").strip() != target
        and str(j.get("title") or "").strip() != target
    ]
    if len(remaining) == len(jobs):
        return False
    save_jobs(remaining)
    return True


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _expand_query_terms(query: str) -> List[str]:
    q = _norm(query)
    if not q:
        return []
    terms = {q}
    for key, aliases in ROLE_SYNONYMS.items():
        k = _norm(key)
        vals = [_norm(v) for v in aliases]
        if q == k or q in k or k in q or any(q == v or v in q for v in vals):
            terms.add(k)
            terms.update(vals)
    for key, aliases in SKILL_SYNONYMS.items():
        k = _norm(key)
        vals = [_norm(v) for v in aliases]
        if q == k or q in k or k in q or any(q == v or v in q for v in vals):
            terms.add(k)
            terms.update(vals)
    return [t for t in terms if t]


def _expand_skill_tokens(skill: str) -> List[str]:
    s = _norm(skill)
    if not s:
        return []
    tokens = {s}
    for canon, aliases in SKILL_SYNONYMS.items():
        if s == canon or s in aliases or any(a in s for a in aliases):
            tokens.add(canon)
            tokens.update(aliases)
    return list(tokens)


def _skill_matches(cv_skill_tokens: List[str], req_skill: str) -> bool:
    req_tokens = _expand_skill_tokens(req_skill)
    if not req_tokens:
        return False
    for rt in req_tokens:
        for ct in cv_skill_tokens:
            if rt == ct or (len(rt) >= 3 and rt in ct) or (len(ct) >= 3 and ct in rt):
                return True
    return False


def _role_matches(cv_roles_text: str, job_title: str, job_sector: str) -> bool:
    blob = _norm(f"{job_title} {job_sector}")
    cv_blob = _norm(cv_roles_text)
    if not cv_blob:
        return False
    for tok in re.split(r"[,/|،\s]+", cv_blob):
        if len(tok) < 2:
            continue
        if tok in blob:
            return True
        for _, aliases in ROLE_SYNONYMS.items():
            if tok in aliases and any(a in blob for a in aliases):
                return True
    return False


def _gov_matches(cv_city: str, job_gov: str) -> bool:
    c = _norm(cv_city)
    g = _norm(job_gov)
    if not c or not g or g == "egypt":
        return False
    pairs = [
        ("cairo", "قاهرة"),
        ("giza", "جيزة"),
        ("alex", "اسكندرية"),
        ("mansoura", "دقهلية"),
        ("dakahlia", "دقهلية"),
        ("assiut", "أسيوط"),
        ("sohag", "سوهاج"),
        ("aswan", "أسوان"),
    ]
    if c in g or g in c:
        return True
    return any((a in c and b in g) or (b in c and a in g) for a, b in pairs)


def compute_radar_report(
    cv: Optional[Dict[str, Any]] = None,
    sector: Optional[str] = None,
    governorate: Optional[str] = None,
    min_score: float = 0.0,
    query: Optional[str] = None,
    limit: int = 100,
) -> Dict[str, Any]:
    cv_data = cv if isinstance(cv, dict) else load_master_cv()
    completeness = evaluate_completeness(cv_data)
    jobs = load_jobs()

    cv_skills_raw = [
        str(s.get("name", "") if isinstance(s, dict) else s).strip()
        for s in (cv_data.get("skills") or [])
        if str(s.get("name", "") if isinstance(s, dict) else s).strip()
    ]
    cv_skill_tokens: List[str] = []
    for sk in cv_skills_raw:
        cv_skill_tokens.extend(_expand_skill_tokens(sk))

    prefs = cv_data.get("preferences") or {}
    target_roles = prefs.get("target_roles") or []
    role_text = " ".join([str(cv_data.get("headline") or ""), *[str(r) for r in target_roles]])
    cv_city = str((cv_data.get("contact") or {}).get("city_egypt") or "")
    preferred_modes = [_norm(m) for m in (prefs.get("work_modes") or [])]

    q_norm = _norm(query or "")
    sec_norm = _norm(sector or "")
    gov_norm = _norm(governorate or "")
    query_terms = _expand_query_terms(q_norm) if q_norm else []

    scored: List[Dict[str, Any]] = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        title = str(job.get("title") or "").strip()
        job_sector = str(job.get("sector") or "General").strip()
        job_gov = str(job.get("governorate") or "Egypt").strip()
        job_mode = _norm(str(job.get("work_mode") or ""))
        req_skills = [str(s).strip() for s in (job.get("required_skills") or []) if str(s).strip()]

        if sec_norm and sec_norm != "all" and _norm(job_sector) != sec_norm:
            continue
        if gov_norm and gov_norm != "all" and gov_norm not in _norm(job_gov):
            continue
        if query_terms:
            blob = _norm(f"{title} {job.get('company','')} {job_sector} {job_gov} {' '.join(req_skills)}")
            if not any(t in blob for t in query_terms):
                continue

        matched_skills = [sk for sk in req_skills if _skill_matches(cv_skill_tokens, sk)]
        gap_skills = [sk for sk in req_skills if sk not in matched_skills]

        skill_ratio = (len(matched_skills) / len(req_skills)) if req_skills else 0.0
        role_hit = _role_matches(role_text, title, job_sector)
        gov_hit = _gov_matches(cv_city, job_gov)
        mode_hit = bool(preferred_modes and job_mode in preferred_modes)

        score = round(
            skill_ratio * 65.0
            + (20.0 if role_hit else 0.0)
            + (10.0 if gov_hit else 0.0)
            + (5.0 if mode_hit else 0.0),
            1,
        )
        if score < float(min_score or 0.0):
            continue

        is_sample = bool(job.get("is_sample")) or job.get("origin") == "local-sample"
        action_plan = (
            [f"أضف المهارات الناقصة إلى Master CV أو مشاريعك: {', '.join(gap_skills[:4])}"]
            if gap_skills
            else ["ملفك جاهز للتقديم المباشر على هذا الدور."]
        )

        item = dict(job)
        item.update({
            "match_score": score,
            "matched_skills": matched_skills,
            "gap_skills": gap_skills,
            "gov_match": gov_hit,
            "mode_match": mode_hit,
            "is_sample": is_sample,
            "action_plan": action_plan,
        })
        scored.append(item)

    scored.sort(key=lambda x: (-float(x.get("match_score", 0.0)), str(x.get("title", ""))))
    top_matches = scored[: max(1, int(limit or 100))]

    return {
        "ok": True,
        "completeness": completeness,
        "total_jobs": len(jobs),
        "matched_count": len(scored),
        "top_matches": top_matches,
    }


def radar_from_saved_cv(
    sector: Optional[str] = None,
    governorate: Optional[str] = None,
    min_score: float = 0.0,
    query: Optional[str] = None,
    limit: int = 100,
) -> Dict[str, Any]:
    return compute_radar_report(
        cv=load_master_cv(),
        sector=sector,
        governorate=governorate,
        min_score=min_score,
        query=query,
        limit=limit,
    )