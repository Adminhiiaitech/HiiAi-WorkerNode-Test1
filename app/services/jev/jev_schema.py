from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ResumeSeniority(BaseModel):
    model_config = ConfigDict(extra="forbid")

    documented_level: Optional[str] = None
    leadership_evidence: List[str] = Field(default_factory=list)


class ResumeScopeAndOwnership(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_ownership: List[str] = Field(default_factory=list)
    architecture_ownership: Optional[bool] = None
    team_size: Optional[int] = None
    budget_ownership: Optional[bool] = None
    system_scale: Optional[str] = None
    delivery_ownership: List[str] = Field(default_factory=list)


class ResumeDomainEnvironment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    industry: Optional[str] = None
    business_model: Optional[str] = None
    organization_type: Optional[str] = None
    regulatory_exposure: List[str] = Field(default_factory=list)


class ResumeExperience(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: str = ""
    company: str = ""
    duration: str = ""
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    duration_years: Optional[float] = None
    responsibilities: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)
    seniority: ResumeSeniority = Field(default_factory=ResumeSeniority)
    scope_and_ownership: ResumeScopeAndOwnership = Field(
        default_factory=ResumeScopeAndOwnership
    )
    domain_environment: ResumeDomainEnvironment = Field(
        default_factory=ResumeDomainEnvironment
    )
    achievements: List[str] = Field(default_factory=list)
    evidence: List[str] = Field(default_factory=list)


class ResumeProject(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = ""
    description: str = ""
    technologies: List[str] = Field(default_factory=list)
    evidence: List[str] = Field(default_factory=list)


class ResumeEducation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    qualification: str = ""
    specialization: str = ""
    institution: str = ""


class StructuredResume(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    summary: str = ""
    total_experience_years: Optional[float] = None
    experience: List[ResumeExperience] = Field(default_factory=list)
    projects: List[ResumeProject] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    education: List[ResumeEducation] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)

    @field_validator(
        "technologies",
        "skills",
        "certifications",
    )
    @classmethod
    def normalize_string_lists(cls, values: List[str]) -> List[str]:
        return [value.strip() for value in values if value.strip()]


class WritingCriterion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Literal[
        "sentence_variation",
        "language_predictability",
        "writing_consistency",
        "repetition",
        "personal_writing_characteristics",
    ]

    score: int = Field(ge=0, le=20)
    observation: str
    evidence: List[str]


class WritingAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal[
        "evaluated",
        "insufficient_text",
    ]

    criteria: List[WritingCriterion]
    authorship: Literal["undetermined"]


class CombinedResumeResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_data: StructuredResume
    writing_analysis: WritingAnalysis
