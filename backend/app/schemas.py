from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    user_id: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    role: str
    created_at: datetime


class ExecutionLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    agent_name: str
    agent_role: str
    message: str
    log_type: str
    created_at: datetime


class CitationCreate(BaseModel):
    source_title: str
    source_url: Optional[str] = None
    citation_format: Optional[str] = "APA"
    quote: Optional[str] = None


class CitationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    source_title: str
    source_url: Optional[str] = None
    citation_format: str
    quote: Optional[str] = None
    authors: Optional[List[str]] = None
    year: Optional[str] = None
    journal: Optional[str] = None
    doi: Optional[str] = None
    source_type: Optional[str] = None
    created_at: datetime


class FindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    claim: str
    confidence_score: float
    source_count: int
    source_quality_score: float
    verification_status: str
    consensus_rationale: Optional[str] = None
    supporting_sources: Optional[List[str]] = []
    contradicting_sources: Optional[List[str]] = []
    credibility_score: float
    reasoning_trace: Optional[str] = None
    evidence_strength: float
    cross_source_agreement: float
    recency_score: float
    contradiction_penalty: float
    citations: List[CitationResponse] = []
    created_at: datetime


class SessionCreate(BaseModel):
    original_query: str = Field(..., min_length=3, max_length=5000)


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_query: str
    status: str
    created_at: datetime


class SessionDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_query: str
    status: str
    report_markdown: Optional[str] = None
    created_at: datetime
    findings: List[FindingResponse] = []
    logs: List[ExecutionLogResponse] = []
