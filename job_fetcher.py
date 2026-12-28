from __future__ import annotations

import hashlib
import json
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from tracker import backup_json

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

SOURCES_FILE = DATA_DIR / "sources_egypt.json"
JOBS_FILE = DATA_DIR / "jobs_egypt.json"
META_FILE = DATA_DIR / "radar_meta.json"

DEFAULT_SOURCES: List[Dict[str, Any]] = []

EGYPT_GOVERNORATES: List[str] = [
    "Cairo", "Giza", "Alexandria", "Qalyubia", "Dakahlia", "Sharqia",
    "Gharbia", "Monufia", "Kafr El Sheikh", "Beheira", "Damietta",
    "Port Said", "Ismailia", "Suez", "North Sinai", "South Sinai",
    "Red Sea", "Fayoum", "Beni Suef", "Minya", "Assiut", "New Valley",
    "Sohag", "Qena", "Luxor", "Aswan", "Matrouh",
]

GOVERNORATE_ALIASES: Dict[str, str] = {
    "cairo": "Cairo", "قاهرة": "Cairo", "القاهرة": "Cairo",
    "giza": "Giza", "جيزة": "Giza", "الجيزة": "Giza",
    "6th of october": "Giza", "السادس من أكتوبر": "Giza",
    "alex": "Alexandria", "alexandria": "Alexandria",
    "اسكندرية": "Alexandria", "الإسكندرية": "Alexandria",
    "qalyubia": "Qalyubia", "قليوبية": "Qalyubia", "القليوبية": "Qalyubia", "banha": "Qalyubia",
    "dakahlia": "Dakahlia", "mansoura": "Dakahlia", "دقهلية": "Dakahlia", "الدقهلية": "Dakahlia", "المنصورة": "Dakahlia",
    "sharqia": "Sharqia", "zagazig": "Sharqia", "شرقية": "Sharqia", "الشرقية": "Sharqia", "العاشر من رمضان": "Sharqia",
    "gharbia": "Gharbia", "tanta": "Gharbia", "غربية": "Gharbia", "الغربية": "Gharbia",
    "monufia": "Monufia", "منوفية": "Monufia", "المنوفية": "Monufia",
    "kafr el sheikh": "Kafr El Sheikh", "كفر الشيخ": "Kafr El Sheikh",
    "beheira": "Beheira", "بحيرة": "Beheira", "البحيرة": "Beheira",
    "damietta": "Damietta", "دمياط": "Damietta",
    "port said": "Port Said", "بورسعيد": "Port Said",
    "ismailia": "Ismailia", "إسماعيلية": "Ismailia", "اسماعيلية": "Ismailia",
    "suez": "Suez", "سويس": "Suez", "السويس": "Suez",
    "north sinai": "North Sinai", "شمال سيناء": "North Sinai",
    "south sinai": "South Sinai", "جنوب سيناء": "South Sinai",
    "red sea": "Red Sea", "hurghada": "Red Sea", "الغردقة": "Red Sea", "البحر الأحمر": "Red Sea",
    "fayoum": "Fayoum", "فيوم": "Fayoum", "الفيوم": "Fayoum",
    "beni suef": "Beni Suef", "بني سويف": "Beni Suef",
    "minya": "Minya", "منيا": "Minya", "المنيا": "Minya",
    "assiut": "Assiut", "أسيوط": "Assiut", "اسيوط": "Assiut",
    "new valley": "New Valley", "الوادي الجديد": "New Valley",
    "sohag": "Sohag", "سوهاج": "Sohag",
    "qena": "Qena", "قنا": "Qena",
    "luxor": "Luxor", "أقصر": "Luxor", "الأقصر": "Luxor",
    "aswan": "Aswan", "أسوان": "Aswan", "اسوان": "Aswan",
    "matrouh": "Matrouh", "مرسى مطروح": "Matrouh", "مطروح": "Matrouh",
}


def ensure_sources_config() -> List[Dict[str, Any]]:
    if not SOURCES_FILE.exists():
        SOURCES_FILE.write_text(
            json.dumps(DEFAULT_SOURCES, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return []
    try:
        data = json.loads(SOURCES_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _stable_id(prefix: str, key_text: str) -> str:
    digest = hashlib.sha1(key_text.encode("utf-8", errors="ignore")).hexdigest()[:10]
    return f"{prefix}-{digest}"


def _fetch_text(
    url: str,
    timeout: int = 15,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Tuple[str, int, str]:
    headers = {
        "User-Agent": "WaziftakRadar/1.4 (+live-source-verifier)",
        "Accept": "application/rss+xml, application/atom+xml, application/xml, application/json, text/plain, */*",
    }
    if extra_headers:
        for k, v in extra_headers.items():
            if isinstance(k, str) and isinstance(v, str):
                headers[k] = v

    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        status_code = getattr(resp, "status", 200)
        content_type = resp.headers.get("Content-Type", "")
        raw = resp.read()
    return raw.decode("utf-8", errors="replace"), int(status_code), content_type


def _normalize_governorate(text: str) -> str:
    t = (text or "").lower()
    for alias, gov in GOVERNORATE_ALIASES.items():
        if alias in t:
            return gov
    return "Egypt"


def _infer_sector(text: str, fallback: str = "General") -> str:
    t = (text or "").lower()
    if any(k in t for k in ("pharmac", "صيدل", "clinical", "drug", "pharmacovigilance")):
        return "Pharmacy & Healthcare"
    if any(k in t for k in ("doctor", "physician", "nurse", "clinic", "hospital", "طب", "تمريض")):
        return "Medical & Healthcare"
    if any(k in t for k in ("civil", "mechanical", "electrical", "architect", "hse", "هندس", "معمار")):
        return "Engineering & Industrial"
    if any(k in t for k in ("data", "python", "ai", "ml", "software", "backend", "frontend", "devops", "مبرمج")):
        return "Tech & Data"
    if any(k in t for k in ("account", "audit", "tax", "finance", "محاسب", "مالي")):
        return "Accounting & Finance"
    return fallback


def _extract_skills_from_text(text: str) -> List[str]:
    t = (text or "").lower()
    candidates = [
        ("Python", r"\bpython\b"),
        ("SQL", r"\bsql\b"),
        ("Excel", r"\bexcel\b|اكسل"),
        ("Power BI", r"power\s*bi"),
        ("Pharmacy", r"pharmac|صيدل"),
        ("Clinical", r"clinical|إكلينيك"),
        ("AutoCAD", r"autocad|\bcad\b"),
        ("HSE", r"\bhse\b|\bosha\b|سلامة"),
        ("ERP", r"\berp\b|\bsap\b|\bodoo\b"),
        ("CRM", r"\bcrm\b|salesforce|hubspot"),
        ("POS", r"\bpos\b|كاشير"),
        ("Inventory", r"inventory|مخزون"),
    ]
    found: List[str] = []
    for label, pat in candidates:
        if re.search(pat, t):
            found.append(label)
    return found


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1].lower() if "}" in tag else tag.lower()


def _extract_reliefweb_company(fields: Dict[str, Any]) -> str:
    sources = fields.get("source")
    if isinstance(sources, list) and sources:
        first = sources[0]
        if isinstance(first, dict) and first.get("name"):
            return str(first["name"]).strip()
    return ""


def _extract_reliefweb_location(fields: Dict[str, Any]) -> str:
    countries = fields.get("country")
    if isinstance(countries, list) and countries:
        names = [str(c.get("name") or "").strip() for c in countries if isinstance(c, dict) and c.get("name")]
        if names:
            return ", ".join(names)
    return ""


def _normalize_job_record(
    raw: Dict[str, Any],
    source_name: str,
    default_sector: str,
    now_iso: str,
    *,
    is_rss: bool = False,
) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    if "legal" in raw and not any(k in raw for k in ("title", "position", "role", "job_title", "fields")):
        return None

    fields = raw.get("fields") if isinstance(raw.get("fields"), dict) else {}

    title = str(
        raw.get("title")
        or raw.get("position")
        or raw.get("role")
        or raw.get("job_title")
        or fields.get("title")
        or ""
    ).strip()
    if not title:
        return None

    url = str(
        raw.get("url")
        or raw.get("apply_url")
        or raw.get("canonical_url")
        or raw.get("link")
        or fields.get("url")
        or ""
    ).strip()

    loc_text = str(
        raw.get("governorate")
        or raw.get("location")
        or raw.get("candidate_required_location")
        or raw.get("city")
        or _extract_reliefweb_location(fields)
        or ""
    )
    desc_text = str(
        raw.get("description")
        or raw.get("snippet")
        or raw.get("summary")
        or fields.get("body-html")
        or ""
    )
    blob = f"{title} {loc_text} {desc_text}"

    skills_raw = raw.get("required_skills") or raw.get("tags") or raw.get("skills") or []
    if isinstance(skills_raw, list):
        skills = [str(s).strip() for s in skills_raw if str(s).strip()][:12]
    else:
        skills = []
    if not skills:
        skills = _extract_skills_from_text(blob)

    company = str(
        raw.get("company")
        or raw.get("company_name")
        or raw.get("organization")
        or _extract_reliefweb_company(fields)
        or source_name
    ).strip()

    sector = str(
        raw.get("sector")
        or ("" if is_rss else raw.get("category"))
        or _infer_sector(blob, default_sector)
    ).strip()

    raw_mode = str(raw.get("work_mode") or "").strip().lower()
    work_mode = raw_mode if raw_mode in ("remote", "hybrid", "onsite") else (
        "remote" if "remote" in blob.lower() else "hybrid"
    )

    job_id = str(raw.get("id") or raw.get("slug") or _stable_id("live", url or f"{source_name}:{title}"))

    return {
        "id": job_id,
        "title": title,
        "sector": sector,
        "company": company,
        "governorate": _normalize_governorate(loc_text or blob),
        "work_mode": work_mode,
        "required_skills": skills,
        "url": url,
        "source": source_name,
        "origin": "live",
        "is_sample": False,
        "fetched_at": now_iso,
    }


def _parse_rss_or_atom(xml_text: str, source_name: str, default_sector: str, now_iso: str) -> List[Dict[str, Any]]:
    root = ET.fromstring(xml_text)
    items: List[Dict[str, Any]] = []

    rss_entries = root.findall(".//item")
    atom_entries = [el for el in root.iter() if _strip_ns(el.tag) == "entry"] if not rss_entries else []

    entries = rss_entries if rss_entries else atom_entries
    for entry in entries:
        title = ""
        link = ""
        desc = ""
        location = ""
        if rss_entries:
            title = (entry.findtext("title") or "").strip()
            link = (entry.findtext("link") or "").strip()
            desc = (entry.findtext("description") or "").strip()
            location = (entry.findtext("location") or "").strip()
        else:
            for child in entry:
                tag = _strip_ns(child.tag)
                if tag == "title" and not title:
                    title = (child.text or "").strip()
                elif tag == "link" and not link:
                    link = (child.attrib.get("href") or child.text or "").strip()
                elif tag in ("summary", "content") and not desc:
                    desc = (child.text or "").strip()

        normalized = _normalize_job_record(
            {"title": title, "link": link, "description": desc, "location": location},
            source_name,
            default_sector,
            now_iso,
            is_rss=True,
        )
        if normalized:
            items.append(normalized)
    return items


def _extract_json_rows(payload: Any, items_path: Optional[str] = None) -> List[Dict[str, Any]]:
    cur = payload
    if items_path:
        for part in str(items_path).split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                cur = None
                break

    if isinstance(cur, list):
        return [r for r in cur if isinstance(r, dict)]

    if isinstance(payload, dict):
        for key in ("jobs", "data", "items", "results", "offers", "vacancies"):
            val = payload.get(key)
            if isinstance(val, list):
                return [r for r in val if isinstance(r, dict)]
            if isinstance(val, dict):
                for sub_key in ("jobs", "items", "results", "data"):
                    if isinstance(val.get(sub_key), list):
                        return [r for r in val[sub_key] if isinstance(r, dict)]
    elif isinstance(payload, list):
        return [r for r in payload if isinstance(r, dict)]
    return []


def _parse_json_jobs(
    raw_text: str,
    source_name: str,
    default_sector: str,
    now_iso: str,
    items_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    payload = json.loads(raw_text)
    rows = _extract_json_rows(payload, items_path=items_path)
    items: List[Dict[str, Any]] = []
    for r in rows:
        normalized = _normalize_job_record(r, source_name, default_sector, now_iso, is_rss=False)
        if normalized:
            items.append(normalized)
    return items


def _build_local_samples(now_iso: str) -> List[Dict[str, Any]]:
    """عينة محلية لتجربة الفلاتر والمحافظات فقط عند خلو البيانات تماماً — ليست إعلاناً حياً."""
    samples = [
        ("Data & BI Specialist", "Tech & Data", "Cairo", "hybrid", ["Python", "SQL", "Power BI"]),
        ("Clinical Pharmacist", "Pharmacy & Healthcare", "Giza", "onsite", ["Pharmacy", "Clinical"]),
        ("Civil & Site Engineer", "Engineering & Industrial", "Alexandria", "onsite", ["AutoCAD", "HSE"]),
        ("Cost Accountant", "Accounting & Finance", "Dakahlia", "onsite", ["Excel", "ERP"]),
        ("Operations Coordinator", "General", "Assiut", "hybrid", ["Excel", "Inventory"]),
        ("Port & Logistics Officer", "Engineering & Industrial", "Port Said", "onsite", ["ERP", "Inventory"]),
    ]
    return [
        {
            "id": _stable_id("sample", f"{title}:{gov}"),
            "title": f"[عينة محلية للتجربة] {title}",
            "sector": sector,
            "company": "عينة محلية للتجربة — ليست إعلاناً حياً",
            "governorate": gov,
            "work_mode": mode,
            "required_skills": skills,
            "url": "",
            "source": "Local Sample (Non-Live)",
            "origin": "local-sample",
            "is_sample": True,
            "fetched_at": now_iso,
        }
        for title, sector, gov, mode, skills in samples
    ]


def sync_egypt_jobs(allow_sample_fallback: bool = True) -> Dict[str, Any]:
    sources = ensure_sources_config()
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    existing_jobs: List[Dict[str, Any]] = []
    if JOBS_FILE.exists():
        try:
            parsed = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
            if isinstance(parsed, list):
                existing_jobs = parsed
        except Exception:
            existing_jobs = []

    by_key: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for j in existing_jobs:
        if not isinstance(j, dict):
            continue
        if j.get("origin") == "local-sample" or j.get("is_sample") is True:
            continue
        key = (
            str(j.get("title", "")).strip().lower(),
            str(j.get("url") or j.get("company") or "").strip().lower(),
        )
        by_key[key] = j

    added = 0
    updated = 0
    statuses: List[Dict[str, Any]] = []
    live_sources_ok = 0

    for src in sources:
        if not isinstance(src, dict):
            continue
        if src.get("enabled") is False:
            statuses.append({
                "name": str(src.get("name") or "Source"),
                "ok": False,
                "skipped": True,
                "error": "Disabled",
            })
            continue

        name = str(src.get("name") or "Source").strip()
        stype = str(src.get("type") or "auto").strip().lower()
        url = str(src.get("url") or "").strip()
        default_sector = str(src.get("sector") or "General").strip()
        items_path = src.get("items_path")
        extra_headers = src.get("headers") if isinstance(src.get("headers"), dict) else None

        if not url:
            statuses.append({"name": name, "ok": False, "error": "Missing URL"})
            continue

        try:
            raw, status_code, content_type = _fetch_text(url, extra_headers=extra_headers)
            stripped = raw.lstrip()
            effective_type = stype
            if stype == "auto":
                effective_type = "json" if stripped.startswith(("{", "[")) else "rss"

            fetched = (
                _parse_json_jobs(raw, name, default_sector, now_iso, items_path=items_path)
                if effective_type in ("json", "api")
                else _parse_rss_or_atom(raw, name, default_sector, now_iso)
            )

            for job in fetched:
                key = (job["title"].lower(), (job.get("url") or job["company"]).lower())
                if key in by_key:
                    by_key[key].update(job)
                    updated += 1
                else:
                    by_key[key] = job
                    added += 1

            live_sources_ok += 1
            statuses.append({
                "name": name,
                "ok": True,
                "type": effective_type,
                "status_code": status_code,
                "content_type": content_type,
                "count": len(fetched),
            })
        except (urllib.error.URLError, TimeoutError, ET.ParseError, json.JSONDecodeError, Exception) as exc:
            statuses.append({"name": name, "ok": False, "type": stype, "error": str(exc)})

    merged = list(by_key.values())
    used_sample_fallback = False
    if not merged and allow_sample_fallback:
        merged = _build_local_samples(now_iso)
        added += len(merged)
        used_sample_fallback = True

    if added or updated:
        backup_json(JOBS_FILE)
        JOBS_FILE.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")

    live_jobs_count = sum(1 for j in merged if j.get("origin") != "local-sample" and not j.get("is_sample"))
    sample_jobs_count = sum(1 for j in merged if j.get("origin") == "local-sample" or j.get("is_sample"))

    meta = {
        "synced_at": now_iso,
        "sources": statuses,
        "live_sources_ok": live_sources_ok,
        "total_jobs": len(merged),
        "live_jobs": live_jobs_count,
        "sample_jobs": sample_jobs_count,
        "used_sample_fallback": used_sample_fallback,
        "governorates_supported": EGYPT_GOVERNORATES,
    }
    META_FILE.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "added": added,
        "updated": updated,
        "total": len(merged),
        "live_jobs": live_jobs_count,
        "sample_jobs": sample_jobs_count,
        "used_sample_fallback": used_sample_fallback,
        "synced_at": now_iso,
        "sources": statuses,
    }