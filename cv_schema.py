from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class ContactInfo(BaseModel):
    model_config = ConfigDict(extra="ignore")

    full_name: str = Field(..., min_length=2)
    email: str
    phone: Optional[str] = None
    city_egypt: str = "6th of October / Giza"
    linkedin_url: Optional[HttpUrl] = None
    github_url: Optional[HttpUrl] = None
    portfolio_url: Optional[HttpUrl] = None


class EvidenceItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    metric_or_outcome: str
    verified_by_user: bool = True


class SkillItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str
    category: str = "General"
    level: str = "intermediate"
    evidence: List[EvidenceItem] = Field(default_factory=list)


class ProjectItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str
    role: str = "Contributor"
    summary: str
    tech_stack: List[str] = Field(default_factory=list)
    impact_metrics: List[str] = Field(default_factory=list)


class ExperienceItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    company: str
    role: str
    employment_type: str = "Full-time"
    period: str = ""
    highlights: str = ""


class CertificationItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str
    issuer: str = ""
    year: Optional[str] = None


class EducationItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    institution: str
    degree: str
    specialization: Optional[str] = None
    graduation_year: Optional[int] = None


class EgyptReadiness(BaseModel):
    model_config = ConfigDict(extra="ignore")

    availability: str = "Immediate"
    military_status: str = ""
    driving_license: str = ""
    transportation: str = ""


class TargetPreferences(BaseModel):
    model_config = ConfigDict(extra="ignore")

    target_roles: List[str] = Field(default_factory=list)
    preferred_governorates: List[str] = Field(default_factory=lambda: ["Cairo", "Giza"])
    work_modes: List[str] = Field(default_factory=lambda: ["remote", "hybrid", "onsite"])
    open_to_relocation: bool = True


class MasterCV(BaseModel):
    model_config = ConfigDict(extra="ignore")

    schema_version: str = "1.1"
    contact: ContactInfo
    headline: str = ""
    summary: str = ""
    skills: List[SkillItem] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    projects: List[ProjectItem] = Field(default_factory=list)
    experiences: List[ExperienceItem] = Field(default_factory=list)
    certifications: List[CertificationItem] = Field(default_factory=list)
    education: List[EducationItem] = Field(default_factory=list)
    languages: List[str] = Field(default_factory=lambda: ["Arabic (Native)", "English"])
    readiness: EgyptReadiness = Field(default_factory=EgyptReadiness)
    preferences: TargetPreferences = Field(default_factory=TargetPreferences)

    def completeness_report(self) -> dict:
        score = 0
        missing: List[str] = []

        if self.contact.full_name and self.contact.email:
            score += 15
        else:
            missing.append("contact")

        if self.headline.strip():
            score += 10
        else:
            missing.append("headline")

        if self.summary.strip():
            score += 15
        else:
            missing.append("summary")

        if len(self.skills) >= 3:
            score += 20
        elif self.skills:
            score += 10
        else:
            missing.append("skills")

        if self.experiences or self.projects:
            score += 20
        else:
            missing.append("experience_or_projects")

        if self.education:
            score += 10
        else:
            missing.append("education")

        if self.certifications or self.soft_skills:
            score += 10
        else:
            missing.append("certifications_or_soft_skills")

        evidence_count = sum(1 for s in self.skills if s.evidence)
        evidence_ratio = round(evidence_count / len(self.skills), 2) if self.skills else 0.0

        return {
            "completeness_score": min(100, score),
            "evidence_ratio": evidence_ratio,
            "missing_blocks": missing,
        }