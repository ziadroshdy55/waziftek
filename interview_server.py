from __future__ import annotations

import json
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
UI_FILE = ROOT_DIR / "ui" / "interview.html"
DATA_FILE = ROOT_DIR / "data" / "master_cv.json"
JOBS_FILE = ROOT_DIR / "data" / "jobs_egypt.json"
META_FILE = ROOT_DIR / "data" / "radar_meta.json"
OUTPUT_FILE = ROOT_DIR / "output" / "cv_generated.html"
DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from cv_generator import build_cv
from cv_schema import MasterCV
from job_fetcher import sync_egypt_jobs
from job_radar import delete_job, ensure_jobs_seed, radar_from_saved_cv
from tracker import backup_json, build_alerts, delete_application, load_applications, upsert_application


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict | list) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        path = urlparse(self.path).path

        if path in ("/", "/interview.html"):
            content = UI_FILE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        if path == "/api/cv":
            if not DATA_FILE.exists():
                self._send_json(404, {"error": "No CV yet"})
                return
            data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            self._send_json(200, data)
            return

        if path == "/api/radar":
            ensure_jobs_seed()
            report = radar_from_saved_cv()
            self._send_json(200, report)
            return

        if path == "/api/radar/meta":
            if not META_FILE.exists():
                self._send_json(200, {"synced_at": None, "sources": [], "total_jobs": len(ensure_jobs_seed())})
                return
            try:
                meta = json.loads(META_FILE.read_text(encoding="utf-8"))
                self._send_json(200, meta)
            except Exception:
                self._send_json(200, {"synced_at": None, "sources": [], "total_jobs": len(ensure_jobs_seed())})
            return

        if path == "/api/jobs/export":
            jobs = ensure_jobs_seed()
            raw = json.dumps(jobs, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="jobs_egypt.json"')
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if path == "/api/applications":
            self._send_json(200, {"applications": load_applications()})
            return

        if path == "/api/alerts":
            ensure_jobs_seed()
            report = radar_from_saved_cv()
            apps = load_applications()
            self._send_json(200, {"alerts": build_alerts(report, apps)})
            return

        if path == "/output/cv_generated.html":
            if not OUTPUT_FILE.exists():
                self.send_response(404)
                self.end_headers()
                return
            content = OUTPUT_FILE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        self.send_response(404)
        self.end_headers()

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"

        if path == "/api/radar/sync":
            try:
                result = sync_egypt_jobs()
                self._send_json(200, result)
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            return

        if path == "/api/cv":
            try:
                payload = json.loads(body)
                cv = MasterCV.model_validate(payload)
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
                return

            backup_json(DATA_FILE)
            DATA_FILE.write_text(
                json.dumps(cv.model_dump(mode="json"), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            self._send_json(200, {"ok": True, "completeness": cv.completeness_report()})
            return

        if path == "/api/cv/generate":
            if not DATA_FILE.exists():
                self._send_json(400, {"error": "احفظ Master CV أولاً قبل التوليد."})
                return
            try:
                payload = json.loads(body) if body.strip() else {}
                target_role = (payload.get("target_role") or "").strip() or None
                lang_arg = (payload.get("lang") or "").strip().lower() or None
                if lang_arg not in ("ar", "en"):
                    lang_arg = None
                out_path = build_cv(target_role=target_role, lang=lang_arg)
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "url": "/output/cv_generated.html",
                        "path": str(out_path),
                    },
                )
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return

        if path == "/api/jobs/import":
            try:
                payload = json.loads(body)
                incoming = payload.get("jobs") if isinstance(payload, dict) else payload
                if not isinstance(incoming, list):
                    self._send_json(400, {"error": "يجب إرسال مصفوفة وظائف JSON."})
                    return
                jobs = ensure_jobs_seed()
                backup_json(JOBS_FILE)
                existing_ids = {j.get("id") for j in jobs}
                added = 0
                for idx, item in enumerate(incoming, start=1):
                    if not isinstance(item, dict) or not str(item.get("title") or "").strip():
                        continue
                    jid = str(item.get("id") or f"imp-{len(jobs) + idx}")
                    if jid in existing_ids:
                        jid = f"{jid}-{len(jobs) + idx}"
                    jobs.append({
                        "id": jid,
                        "title": str(item.get("title")).strip(),
                        "sector": str(item.get("sector") or "General").strip(),
                        "company": str(item.get("company") or "Egypt Employer").strip(),
                        "governorate": str(item.get("governorate") or "Cairo").strip(),
                        "work_mode": str(item.get("work_mode") or "hybrid").strip().lower(),
                        "required_skills": [s.strip() for s in (item.get("required_skills") or []) if str(s).strip()],
                        "source": "Imported JSON",
                    })
                    existing_ids.add(jid)
                    added += 1
                JOBS_FILE.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
                self._send_json(200, {"ok": True, "added": added, "total": len(jobs)})
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        if path == "/api/applications":
            try:
                payload = json.loads(body)
                record = upsert_application(payload)
                self._send_json(200, {"ok": True, "application": record})
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        self.send_response(404)
        self.end_headers()

    def do_DELETE(self) -> None:
        path = urlparse(self.path).path

        if path.startswith("/api/jobs/"):
            job_id = path.removeprefix("/api/jobs/").strip()
            if delete_job(job_id):
                self._send_json(200, {"ok": True, "deleted_id": job_id})
            else:
                self._send_json(404, {"error": "Job not found"})
            return

        if path.startswith("/api/applications/"):
            job_id = path.removeprefix("/api/applications/").strip()
            if delete_application(job_id):
                self._send_json(200, {"ok": True, "deleted_id": job_id})
            else:
                self._send_json(404, {"error": "Application not found"})
            return

        self.send_response(404)
        self.end_headers()


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 8055), Handler)
    url = "http://127.0.0.1:8055"
    print(f"وظيفتك - Running at {url}")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()