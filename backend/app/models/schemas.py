"""Pydantic models for the user profile, scheme data and the HTTP API."""
from __future__ import annotations

from typing import Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# --------------------------------------------------------------------------- enums
Gender = Literal["male", "female", "transgender"]
Residence = Literal["rural", "urban"]
Category = Literal["general", "obc", "sc", "st", "ews"]
MaritalStatus = Literal["single", "married", "widowed", "divorced"]
Occupation = Literal[
    "farmer", "student", "salaried", "self_employed", "daily_wage", "street_vendor",
    "artisan", "unemployed", "homemaker", "retired",
]
EducationLevel = Literal["none", "primary", "secondary", "higher_secondary", "graduate", "postgraduate"]
Lang = Literal["hi", "en", "hinglish"]

# Indian states and union territories: code -> (English name, Hindi name, extra aliases)
STATES: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "AP": ("Andhra Pradesh", "आंध्र प्रदेश", ("andhra",)),
    "AR": ("Arunachal Pradesh", "अरुणाचल प्रदेश", ("arunachal",)),
    "AS": ("Assam", "असम", ("asam",)),
    "BR": ("Bihar", "बिहार", ("patna",)),
    "CG": ("Chhattisgarh", "छत्तीसगढ़", ("chattisgarh", "chhatisgarh", "raipur")),
    "GA": ("Goa", "गोवा", ()),
    "GJ": ("Gujarat", "गुजरात", ("ahmedabad", "surat")),
    "HR": ("Haryana", "हरियाणा", ("gurgaon", "gurugram")),
    "HP": ("Himachal Pradesh", "हिमाचल प्रदेश", ("himachal", "shimla")),
    "JH": ("Jharkhand", "झारखंड", ("ranchi",)),
    "KA": ("Karnataka", "कर्नाटक", ("bengaluru", "bangalore")),
    "KL": ("Kerala", "केरल", ()),
    "MP": ("Madhya Pradesh", "मध्य प्रदेश", ("bhopal", "indore")),
    "MH": ("Maharashtra", "महाराष्ट्र", ("mumbai", "pune", "nagpur")),
    "MN": ("Manipur", "मणिपुर", ()),
    "ML": ("Meghalaya", "मेघालय", ()),
    "MZ": ("Mizoram", "मिज़ोरम", ()),
    "NL": ("Nagaland", "नागालैंड", ()),
    "OD": ("Odisha", "ओडिशा", ("orissa", "bhubaneswar")),
    "PB": ("Punjab", "पंजाब", ("ludhiana", "amritsar")),
    "RJ": ("Rajasthan", "राजस्थान", (
        "jaipur", "jodhpur", "udaipur", "kota", "ajmer", "bikaner", "alwar", "bhilwara", "sikar", "bharatpur", "barmer",
        "jaisalmer", "chittorgarh", "tonk", "nagaur", "jhunjhunu", "pali", "dausa", "जयपुर", "जोधपुर", "उदयपुर", "कोटा",
        "अजमेर", "बीकानेर", "अलवर", "भीलवाड़ा", "सीकर", "मारवाड़", "marwar")),
    "SK": ("Sikkim", "सिक्किम", ()),
    "TN": ("Tamil Nadu", "तमिलनाडु", ("chennai",)),
    "TG": ("Telangana", "तेलंगाना", ("hyderabad",)),
    "TR": ("Tripura", "त्रिपुरा", ()),
    "UP": ("Uttar Pradesh", "उत्तर प्रदेश", (
        "lucknow", "kanpur", "varanasi", "banaras", "prayagraj", "allahabad", "agra", "gorakhpur",
        "meerut", "ghaziabad", "noida", "bareilly", "aligarh", "moradabad", "jhansi", "ayodhya",
        "lakhnau", "लखनऊ", "कानपुर", "वाराणसी", "प्रयागराज", "आगरा", "गोरखपुर", "यूपी")),
    "UK": ("Uttarakhand", "उत्तराखंड", ("uttaranchal", "dehradun")),
    "WB": ("West Bengal", "पश्चिम बंगाल", ("bengal", "kolkata")),
    "AN": ("Andaman and Nicobar Islands", "अंडमान और निकोबार", ("andaman",)),
    "CH": ("Chandigarh", "चंडीगढ़", ()),
    "DH": ("Dadra and Nagar Haveli and Daman and Diu", "दादरा और नगर हवेली और दमन और दीव", ("daman", "dadra")),
    "DL": ("Delhi", "दिल्ली", ("new delhi", "dilli")),
    "JK": ("Jammu and Kashmir", "जम्मू और कश्मीर", ("jammu", "kashmir", "srinagar")),
    "LA": ("Ladakh", "लद्दाख", ("leh",)),
    "LD": ("Lakshadweep", "लक्षद्वीप", ()),
    "PY": ("Puducherry", "पुडुचेरी", ("pondicherry",)),
}

PROFILE_FIELDS: tuple[str, ...] = (
    "age", "gender", "state", "residence", "annual_income", "category", "is_minority",
    "marital_status", "occupation", "land_owned_acres", "is_income_tax_payer", "is_govt_employee",
    "has_bpl_card", "has_disability", "disability_percent", "education_level", "is_student",
    "is_pregnant_or_lactating", "num_children", "has_girl_child_under_10",
    "owns_pucca_house", "has_bank_account",
)
CRITICAL_FIELDS: tuple[str, ...] = ("state", "age", "annual_income", "occupation")
BOOL_FIELDS: tuple[str, ...] = (
    "is_minority", "is_income_tax_payer", "is_govt_employee", "has_bpl_card", "has_disability",
    "is_student", "is_pregnant_or_lactating", "has_girl_child_under_10", "owns_pucca_house",
    "has_bank_account",
)


class UserProfile(BaseModel):
    """Structured user profile (PRD 8.1). Unknown fields stay None — the system never guesses."""

    model_config = ConfigDict(extra="ignore")

    age: Optional[int] = Field(None, ge=0, le=120)
    gender: Optional[Gender] = None
    state: Optional[str] = None
    residence: Optional[Residence] = None
    annual_income: Optional[int] = Field(None, ge=0)
    category: Optional[Category] = None
    is_minority: Optional[bool] = None
    marital_status: Optional[MaritalStatus] = None
    occupation: Optional[Occupation] = None
    land_owned_acres: Optional[float] = Field(None, ge=0)
    is_income_tax_payer: Optional[bool] = None
    is_govt_employee: Optional[bool] = None
    has_bpl_card: Optional[bool] = None
    has_disability: Optional[bool] = None
    disability_percent: Optional[int] = Field(None, ge=0, le=100)
    education_level: Optional[EducationLevel] = None
    is_student: Optional[bool] = None
    is_pregnant_or_lactating: Optional[bool] = None
    num_children: Optional[int] = Field(None, ge=0, le=20)
    has_girl_child_under_10: Optional[bool] = None
    owns_pucca_house: Optional[bool] = None
    has_bank_account: Optional[bool] = None

    @field_validator("state")
    @classmethod
    def _valid_state(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip().upper()
        if v not in STATES:
            raise ValueError(f"unknown state code {v}")
        return v

    @model_validator(mode="after")
    def _derive(self) -> "UserProfile":
        # Logical consequences only (never guesses):
        if self.has_disability is False and self.disability_percent is None:
            self.disability_percent = 0
        if self.disability_percent is not None and self.disability_percent > 0 and self.has_disability is None:
            self.has_disability = True
        if self.occupation == "student" and self.is_student is None:
            self.is_student = True
        if self.num_children == 0 and self.has_girl_child_under_10 is None:
            self.has_girl_child_under_10 = False
        return self


def merge_profile(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """Overlay non-null values from ``new`` on ``old`` and re-validate."""
    merged = dict(old)
    for k, v in new.items():
        if k in PROFILE_FIELDS and v is not None:
            merged[k] = v
    return UserProfile(**merged).model_dump()


# --------------------------------------------------------------------------- schemes
Op = Literal["eq", "neq", "in", "not_in", "gt", "gte", "lt", "lte", "is_true", "is_false"]


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: str
    op: Op
    value: Any = None

    @model_validator(mode="after")
    def _check(self) -> "Rule":
        if self.field not in PROFILE_FIELDS:
            raise ValueError(f"unknown profile field in rule: {self.field}")
        if self.op in ("in", "not_in") and not isinstance(self.value, list):
            raise ValueError(f"op {self.op} needs a list value")
        if self.op in ("gt", "gte", "lt", "lte") and not isinstance(self.value, (int, float)):
            raise ValueError(f"op {self.op} needs a numeric value")
        return self


class RuleGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    all: Optional[list[Union["RuleGroup", Rule]]] = None
    any: Optional[list[Union["RuleGroup", Rule]]] = None

    @model_validator(mode="after")
    def _one(self) -> "RuleGroup":
        if (self.all is None) == (self.any is None):
            raise ValueError("a rule group needs exactly one of 'all' or 'any'")
        items = self.all if self.all is not None else self.any
        if not items:
            raise ValueError("a rule group cannot be empty")
        return self


class LText(BaseModel):
    en: str
    hi: str


class LList(BaseModel):
    en: list[str]
    hi: list[str]


class Scheme(BaseModel):
    """Scheme record (PRD 8.2, plus optional 'aliases' and 'description' used for search/RAG)."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9_]+$")
    name: LText
    aliases: list[str] = Field(default_factory=list)
    level: Literal["central", "state"]
    state: Optional[str] = None
    ministry: str
    category: list[str]
    benefit: LText
    benefit_value_inr: Optional[int] = None
    eligibility: RuleGroup
    documents: list[str]
    steps: LList
    description: Optional[LText] = None
    apply_url: str = Field(pattern=r"^https://")
    source_url: str = Field(pattern=r"^https://")
    last_verified: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    verified_by: str

    @model_validator(mode="after")
    def _state_level(self) -> "Scheme":
        if self.level == "state" and not self.state:
            raise ValueError("state-level scheme needs a state code")
        if self.state and self.state not in STATES:
            raise ValueError(f"unknown state code {self.state}")
        return self


# --------------------------------------------------------------------------- API
class SessionResponse(BaseModel):
    session_id: str
    expires_in_minutes: int


class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    message: str = Field("", max_length=1000)
    simple_mode: bool = False
    for_someone_else: bool = False
    language_hint: Optional[Lang] = None
    profile_patch: Optional[dict[str, Any]] = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    language: Lang
    intent: str
    followup_question: Optional[str] = None
    followup_field: Optional[str] = None
    chips: list[dict[str, str]] = Field(default_factory=list)
    profile: dict[str, Any] = Field(default_factory=dict)
    profile_display: list[dict[str, str]] = Field(default_factory=list)
    results: dict[str, Any] = Field(default_factory=dict)
    checklist: list[dict[str, Any]] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    disclaimer: str = ""
    guardrail_passed: bool = True


class VoiceResponse(BaseModel):
    transcript: str
    language: Lang


class HealthResponse(BaseModel):
    status: str
    schemes: int
    mock_llm: bool
    llm_configured: bool
    rag_backend: str
    version: str
