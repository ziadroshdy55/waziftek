from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from cv_schema import MasterCV
from job_radar import ensure_jobs_seed, run_radar
from tracker import build_alerts, load_applications


def main() -> int:
    errors = []
    cv_path = DATA_DIR / "master_cv.json"

    if cv_path.exists():
        try:
            raw = json.loads(cv_path.read_text(encoding="utf-8"))
            cv = MasterCV.model_validate(raw)
            report = run_radar(cv)
            apps = load_applications()
            alerts = build_alerts(report, apps)
            print(
                f"[OK] MasterCV valid | Readiness: {cv.completeness_report()['completeness_score']}% "
                f"| Jobs: {report['total_jobs']} | Apps: {len(apps)} | Alerts: {len(alerts)}"
            )
        except Exception as exc:
            errors.append(f"MasterCV/Radar check failed: {exc}")
    else:
        jobs = ensure_jobs_seed()
        print(f"[INFO] No master_cv.json yet. Seeded {len(jobs)} Egypt jobs.")

    for name in ("jobs_egypt.json", "applications.json"):
        p = DATA_DIR / name
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if not isinstance(data, list):
                    errors.append(f"{name} is not a JSON list.")
            except Exception as exc:
                errors.append(f"{name} invalid JSON: {exc}")

    if errors:
        for err in errors:
            print(f"[ERROR] {err}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())