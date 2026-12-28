from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
MASTER_CV_PATH = DATA_DIR / "master_cv.json"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from cv_schema import (
    ContactInfo,
    EducationItem,
    EvidenceItem,
    ExperienceItem,
    MasterCV,
    ProficiencyLevel,
    ProjectItem,
    SkillItem,
    TargetPreferences,
    WorkMode,
)


def _prompt(label: str, default: Optional[str] = None, required: bool = False) -> str:
    while True:
        suffix = f" [{default}]" if default else ""
        val = input(f"{label}{suffix}: ").strip()
        if val:
            return val
        if default is not None:
            return default
        if not required:
            return ""
        print("هذا الحقل مطلوب، من فضلك أدخل قيمة.")


def _prompt_optional_url(label: str) -> Optional[str]:
    val = input(f"{label} (اتركه فارغاً للتخطي): ").strip()
    if not val:
        return None
    if not (val.startswith("http://") or val.startswith("https://")):
        val = "https://" + val
    return val


def _prompt_csv(label: str, default: Optional[List[str]] = None) -> List[str]:
    default_str = ", ".join(default) if default else ""
    raw = _prompt(label, default=default_str if default else None, required=False)
    if not raw:
        return default or []
    return [item.strip() for item in raw.split(",") if item.strip()]


def _parse_date_optional(label: str) -> Optional[date]:
    raw = input(f"{label} (YYYY-MM-DD أو اتركه فارغاً): ").strip()
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        print("صيغة التاريخ غير صحيحة، سيتم تجاهله.")
        return None


def _prompt_level() -> ProficiencyLevel:
    print("مستوى الإتقان: 1) beginner  2) intermediate  3) advanced  4) expert")
    choice = _prompt("اختر رقم", default="3")
    mapping = {
        "1": ProficiencyLevel.BEGINNER,
        "2": ProficiencyLevel.INTERMEDIATE,
        "3": ProficiencyLevel.ADVANCED,
        "4": ProficiencyLevel.EXPERT,
    }
    return mapping.get(choice, ProficiencyLevel.INTERMEDIATE)


def _prompt_work_modes() -> List[WorkMode]:
    print("أنظمة العمل المفضلة (افصل بفاصلة): remote, hybrid, onsite")
    raw = _prompt_csv("الأنظمة", default=["remote", "hybrid"])
    modes: List[WorkMode] = []
    for item in raw:
        low = item.lower()
        if low in ("remote", "عن بعد"):
            modes.append(WorkMode.REMOTE)
        elif low in ("hybrid", "هجين"):
            modes.append(WorkMode.HYBRID)
        elif low in ("onsite", "on-site", "من المقر"):
            modes.append(WorkMode.ONSITE)
    return modes or [WorkMode.REMOTE, WorkMode.HYBRID]


def load_existing_cv() -> Optional[MasterCV]:
    if not MASTER_CV_PATH.exists():
        return None
    try:
        raw = json.loads(MASTER_CV_PATH.read_text(encoding="utf-8"))
        return MasterCV.model_validate(raw)
    except Exception as exc:
        print(f"تعذر قراءة الملف الحالي ({exc})، سنبدأ ملفاً جديداً.")
        return None


def save_cv(cv: MasterCV) -> Path:
    MASTER_CV_PATH.write_text(
        json.dumps(cv.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return MASTER_CV_PATH


def run_interview() -> MasterCV:
    existing = load_existing_cv()
    if existing:
        print(f"\nتم العثور على ملف سابق باسم: {existing.contact.full_name}")
        reuse = _prompt("هل تريد التعديل فوقه؟ (y/n)", default="y").lower()
        if reuse != "y":
            existing = None

    print("\n=== 1. بيانات التواصل والهوية المهنية ===")
    full_name = _prompt(
        "الاسم الكامل",
        default=existing.contact.full_name if existing else None,
        required=True,
    )
    email = _prompt(
        "البريد الإلكتروني",
        default=existing.contact.email if existing else None,
        required=True,
    )
    phone = _prompt("رقم الهاتف", default=existing.contact.phone if existing else None)
    city_egypt = _prompt(
        "المدينة/المحافظة في مصر",
        default=existing.contact.city_egypt if existing else "6th of October / Giza",
    )
    linkedin_url = _prompt_optional_url("رابط LinkedIn")
    github_url = _prompt_optional_url("رابط GitHub")
    portfolio_url = _prompt_optional_url("رابط Portfolio / الموقع")

    contact = ContactInfo(
        full_name=full_name,
        email=email,
        phone=phone or None,
        city_egypt=city_egypt or "Cairo",
        linkedin_url=linkedin_url,
        github_url=github_url,
        portfolio_url=portfolio_url,
    )

    headline = _prompt(
        "العنوان المهني (Headline)",
        default=existing.headline if existing and existing.headline else "AI & Software Engineer | Data Analytics",
    )
    summary = _prompt(
        "نبذة مختصرة (Summary)",
        default=existing.summary if existing and existing.summary else "",
    )

    print("\n=== 2. التعليم ===")
    education: List[EducationItem] = list(existing.education) if existing else []
    add_edu = _prompt("إضافة/تحديث مؤهل دراسي؟ (y/n)", default="y" if not education else "n").lower()
    if add_edu == "y":
        institution = _prompt("اسم الجامعة/الكلية", default="Faculty of Computers and Artificial Intelligence")
        degree = _prompt("الدرجة العلمية", default="B.Sc.")
        specialization = _prompt("التخصص", default="Artificial Intelligence")
        grad_raw = _prompt("سنة التخرج", default="2026")
        grad_year = int(grad_raw) if grad_raw.isdigit() else None
        gpa = _prompt("التقدير / GPA (اختياري)", default="")
        education.append(
            EducationItem(
                institution=institution,
                degree=degree,
                specialization=specialization or None,
                graduation_year=grad_year,
                gpa_or_grade=gpa or None,
            )
        )

    print("\n=== 3. المهارات وإثباتات المصداقية (Evidence) ===")
    skills: List[SkillItem] = list(existing.skills) if existing else []
    while True:
        add_skill = _prompt("إضافة مهارة جديدة؟ (y/n)", default="y" if len(skills) < 3 else "n").lower()
        if add_skill != "y":
            break
        name = _prompt("اسم المهارة (مثال: Python, FastAPI, SQL, Power BI)", required=True)
        category = _prompt("التصنيف (AI, Backend, Data Analytics, DevOps)", default="AI")
        level = _prompt_level()
        years_raw = _prompt("سنوات الخبرة/التطبيق (اختياري)", default="")
        years_exp = float(years_raw) if years_raw.replace(".", "", 1).isdigit() else None

        evidence: List[EvidenceItem] = []
        metric = _prompt("دليل/أثر حقيقي (رقم، سرعة، دقة، أو مشروع استخدمت فيه المهارة)", default="")
        artifact = _prompt_optional_url("رابط إثبات (GitHub / Demo / Report)")
        if metric or artifact:
            evidence.append(EvidenceItem(metric_or_outcome=metric or None, artifact_url=artifact))

        skills.append(
            SkillItem(
                name=name,
                category=category,
                level=level,
                years_experience=years_exp,
                evidence=evidence,
            )
        )

    print("\n=== 4. المشاريع ===")
    projects: List[ProjectItem] = list(existing.projects) if existing else []
    while True:
        add_proj = _prompt("إضافة مشروع؟ (y/n)", default="y" if not projects else "n").lower()
        if add_proj != "y":
            break
        title = _prompt("اسم المشروع", required=True)
        role = _prompt("دورك في المشروع", default="AI & Software Engineer")
        summary_proj = _prompt("وصف مختصر للمشروع", required=True)
        tech_stack = _prompt_csv("الأدوات/التقنيات (مفصولة بفاصلة)", default=["Python"])
        impact_metrics = _prompt_csv("نتائج أو أرقام محققة (مفصولة بفاصلة)")
        repo_url = _prompt_optional_url("رابط GitHub أو Demo")
        projects.append(
            ProjectItem(
                title=title,
                role=role,
                summary=summary_proj,
                tech_stack=tech_stack,
                impact_metrics=impact_metrics,
                repo_or_demo_url=repo_url,
            )
        )

    print("\n=== 5. الخبرات / التدريبات / الفريلانس ===")
    experiences: List[ExperienceItem] = list(existing.experiences) if existing else []
    while True:
        add_exp = _prompt("إضافة خبرة أو تدريب؟ (y/n)", default="n").lower()
        if add_exp != "y":
            break
        company = _prompt("اسم الشركة/الجهة", required=True)
        title_exp = _prompt("المسمى الوظيفي", required=True)
        emp_type = _prompt("النوع (Full-time / Internship / Freelance)", default="Full-time")
        loc_eg = _prompt("المكان في مصر", default="Cairo / Remote")
        start_dt = _parse_date_optional("تاريخ البداية")
        end_dt = _parse_date_optional("تاريخ النهاية")
        is_curr = _prompt("هل ما زلت تعمل هناك؟ (y/n)", default="n").lower() == "y"
        highlights = _prompt_csv("أبرز الإنجازات (مفصولة بفاصلة)")
        experiences.append(
            ExperienceItem(
                company=company,
                title=title_exp,
                employment_type=emp_type,
                location_egypt=loc_eg or None,
                start_date=start_dt,
                end_date=end_dt,
                is_current=is_curr,
                highlights=highlights,
            )
        )

    print("\n=== 6. تفضيلات سوق العمل في مصر ===")
    target_roles = _prompt_csv(
        "المسميات الوظيفية المستهدفة",
        default=existing.preferences.target_roles if existing and existing.preferences.target_roles else ["AI Engineer", "Data Analyst"],
    )
    govs = _prompt_csv(
        "المحافظات المفضلة في مصر",
        default=existing.preferences.preferred_governorates if existing else ["Cairo", "Giza", "Alexandria"],
    )
    modes = _prompt_work_modes()
    relocation = _prompt("مستعد للانتقال بين المحافظات؟ (y/n)", default="y").lower() == "y"

    languages = _prompt_csv(
        "اللغات",
        default=existing.languages if existing else ["Arabic (Native)", "English"],
    )

    cv = MasterCV(
        contact=contact,
        headline=headline,
        summary=summary,
        skills=skills,
        projects=projects,
        experiences=experiences,
        education=education,
        languages=languages,
        preferences=TargetPreferences(
            target_roles=target_roles,
            preferred_governorates=govs,
            work_modes=modes,
            open_to_relocation=relocation,
        ),
    )

    saved_path = save_cv(cv)
    report = cv.completeness_report()
    print(f"\nتم حفظ الملف بنجاح في: {saved_path}")
    print("تقرير الجاهزية:", report)
    return cv


if __name__ == "__main__":
    run_interview()