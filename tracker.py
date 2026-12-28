from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
BACKUP_DIR = DATA_DIR / "backups"
DATA_DIR.mkdir(parents=True, exist_ok=True)
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
APPLICATIONS_FILE = DATA_DIR / "applications.json"

VALID_STATUSES = {"saved", "applied", "interview", "offer", "rejected"}


def backup_json(file_path: Path) -> Optional[Path]:
    if not file_path.exists():
        return None
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = BACKUP_DIR / f"{file_path.stem}_{stamp}{file_path.suffix}"
    shutil.copy2(file_path, dest)
    return dest


def load_applications() -> List[Dict[str, Any]]:
    if not APPLICATIONS_FILE.exists():
        APPLICATIONS_FILE.write_text("[]", encoding="utf-8")
        return []
    try:
        data = json.loads(APPLICATIONS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_applications(items: List[Dict[str, Any]]) -> None:
    APPLICATIONS_FILE.write_text(
        json.dumps(items, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def delete_application(job_id: str) -> bool:
    items = load_applications()
    filtered = [a for a in items if str(a.get("job_id")) != str(job_id)]
    if len(filtered) == len(items):
        return False
    save_applications(filtered)
    return True


def upsert_application(entry: Dict[str, Any]) -> Dict[str, Any]:
    items = load_applications()
    job_id = str(entry.get("job_id") or "").strip()
    title = str(entry.get("title") or "").strip()
    company = str(entry.get("company") or "").strip()
    status = str(entry.get("status") or "saved").strip().lower()
    if status not in VALID_STATUSES:
        status = "saved"

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    existing_match = next(
        (x for x in items if job_id and str(x.get("job_id")) == job_id),
        None,
    )

    record = {
        "job_id": job_id or f"manual-{len(items) + 1}",
        "title": title or (existing_match.get("title") if existing_match else "Untitled Role"),
        "company": company or (existing_match.get("company") if existing_match else "Egypt Employer"),
        "governorate": str(entry.get("governorate") or (existing_match.get("governorate") if existing_match else "Cairo")).strip(),
        "work_mode": str(entry.get("work_mode") or (existing_match.get("work_mode") if existing_match else "hybrid")).strip().lower(),
        "match_score": float(entry.get("match_score") if entry.get("match_score") is not None else (existing_match.get("match_score") if existing_match else 0.0)),
        "gap_skills": list(entry.get("gap_skills") if entry.get("gap_skills") is not None else (existing_match.get("gap_skills") if existing_match else [])),
        "status": status,
        "notes": str(entry.get("notes") if entry.get("notes") is not None else (existing_match.get("notes") if existing_match else "")).strip(),
        "updated_at": now,
    }

    for idx, existing in enumerate(items):
        if existing.get("job_id") == record["job_id"]:
            items[idx] = record
            save_applications(items)
            return record

    items.insert(0, record)
    save_applications(items)
    return record


def build_alerts(radar_report: Dict[str, Any], applications: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    alerts: List[Dict[str, str]] = []
    tracked_ids = {a.get("job_id") for a in applications if a.get("status") in {"applied", "interview", "offer"}}

    top_matches = radar_report.get("top_matches") or []
    high_unapplied = [j for j in top_matches if float(j.get("match_score") or 0) >= 70 and j.get("id") not in tracked_ids]
    if high_unapplied:
        names = "، ".join(j.get("title", "") for j in high_unapplied[:3])
        alerts.append({
            "level": "high",
            "title": "فرص بتطابق مرتفع لم تُقدّم عليها بعد",
            "detail": f"أبرز الوظائف: {names}",
        })

    gap_counts: Dict[str, int] = {}
    for j in top_matches[:5]:
        for g in j.get("gap_skills") or []:
            gap_counts[g] = gap_counts.get(g, 0) + 1
    if gap_counts:
        top_gaps = sorted(gap_counts.items(), key=lambda x: x[1], reverse=True)[:3]
        formatted = "، ".join(f"{k} ({v} وظائف)" for k, v in top_gaps)
        alerts.append({
            "level": "warn",
            "title": "أكثر الفجوات تكراراً في رادار مصر",
            "detail": formatted,
        })

    interviews = [a for a in applications if a.get("status") == "interview"]
    if interviews:
        alerts.append({
            "level": "info",
            "title": "مقابلات نشطة للمتابعة",
            "detail": f"لديك {len(interviews)} فرصة في مرحلة المقابلة.",
        })

    return alerts