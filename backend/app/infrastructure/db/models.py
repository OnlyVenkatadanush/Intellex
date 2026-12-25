import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.app.database import Base


class DBUser(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=True)
    role = Column(String, nullable=False, default="Researcher")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    sessions = relationship("DBSession", back_populates="user", cascade="all, delete-orphan")
    memories = relationship("DBMemory", back_populates="user", cascade="all, delete-orphan")
    notebooks = relationship("DBNotebook", back_populates="user", cascade="all, delete-orphan")


class DBNotebook(Base):
    __tablename__ = "notebooks"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    raw_idea = Column(Text, nullable=False)
    status = Column(String(40), nullable=False, default="DRAFT", index=True)
    source_health = Column(JSON, nullable=True)
    similarity_map = Column(JSON, nullable=True)
    discovery_cache = Column(JSON, nullable=True)
    report_summary = Column(Text, nullable=True)
    no_close_match = Column(Boolean, nullable=False, default=False)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user = relationship("DBUser", back_populates="notebooks")
    idea_spec = relationship("DBIdeaSpec", back_populates="notebook", uselist=False, cascade="all, delete-orphan")
    pdfs = relationship("DBNotebookPDF", back_populates="notebook", cascade="all, delete-orphan")
    works = relationship("DBCandidateWork", back_populates="notebook", cascade="all, delete-orphan")
    passages = relationship("DBWorkPassage", back_populates="notebook", cascade="all, delete-orphan")
    comparisons = relationship("DBWorkComparison", back_populates="notebook", cascade="all, delete-orphan")
    gaps = relationship("DBResearchGap", back_populates="notebook", cascade="all, delete-orphan")
    refined_topics = relationship("DBRefinedTopic", back_populates="notebook", cascade="all, delete-orphan")
    chat_messages = relationship("DBChatMessage", back_populates="notebook", cascade="all, delete-orphan")
    events = relationship("DBExecutionEvent", back_populates="notebook", cascade="all, delete-orphan")


class DBIdeaSpec(Base):
    __tablename__ = "idea_specs"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    notebook_id = Column(String, ForeignKey("notebooks.id", ondelete="CASCADE"), nullable=False, unique=True)
    problem = Column(Text, nullable=False, default="")
    method = Column(Text, nullable=False, default="")
    data = Column(Text, nullable=False, default="")
    domain = Column(Text, nullable=False, default="")
    search_queries = Column(JSON, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    notebook = relationship("DBNotebook", back_populates="idea_spec")


class DBNotebookPDF(Base):
    __tablename__ = "notebook_pdfs"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    notebook_id = Column(String, ForeignKey("notebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    file_hash = Column(String(64), nullable=False, index=True)
    size_bytes = Column(Integer, nullable=False)
    total_tokens = Column(Integer, nullable=False, default=0)
    chunk_count = Column(Integer, nullable=False, default=0)
    selected = Column(Boolean, nullable=False, default=True)
    summary = Column(Text, nullable=True)
    qdrant_doc_id = Column(String(128), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    notebook = relationship("DBNotebook", back_populates="pdfs")


class DBCandidateWork(Base):
    __tablename__ = "candidate_works"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    notebook_id = Column(String, ForeignKey("notebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    canonical_id = Column(String(255), nullable=False, index=True)
    title = Column(Text, nullable=False)
    authors = Column(JSON, nullable=True)
    year = Column(String(20), nullable=True)
    venue = Column(String(255), nullable=True)
    source_provider = Column(String(64), nullable=False)
    url = Column(Text, nullable=True)
    doi = Column(String(255), nullable=True)
    abstract_text = Column(Text, nullable=True)
    full_text = Column(Text, nullable=True)
    has_full_text = Column(Boolean, nullable=False, default=False)
    similarity_score = Column(Float, nullable=False, default=0.0)
    rerank_score = Column(Float, nullable=False, default=0.0)
    is_top_10 = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    notebook = relationship("DBNotebook", back_populates="works")
    passages = relationship("DBWorkPassage", back_populates="work", cascade="all, delete-orphan")


class DBWorkPassage(Base):
    __tablename__ = "work_passages"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    notebook_id = Column(String, ForeignKey("notebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    work_id = Column(String, ForeignKey("candidate_works.id", ondelete="CASCADE"), nullable=True, index=True)
    pdf_id = Column(String, ForeignKey("notebook_pdfs.id", ondelete="CASCADE"), nullable=True, index=True)
    source_scope = Column(String(32), nullable=False)
    chunk_index = Column(Integer, nullable=False, default=0)
    passage_text = Column(Text, nullable=False)
    token_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    notebook = relationship("DBNotebook", back_populates="passages")
    work = relationship("DBCandidateWork", back_populates="passages")


class DBWorkComparison(Base):
    __tablename__ = "work_comparisons"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    notebook_id = Column(String, ForeignKey("notebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    work_id = Column(String, ForeignKey("candidate_works.id", ondelete="CASCADE"), nullable=False, index=True)
    rank = Column(Integer, nullable=False)
    problem_match = Column(String(16), nullable=False)
    problem_rationale = Column(Text, nullable=False)
    method_match = Column(String(16), nullable=False)
    method_rationale = Column(Text, nullable=False)
    data_match = Column(String(16), nullable=False)
    data_rationale = Column(Text, nullable=False)
    domain_match = Column(String(16), nullable=False)
    domain_rationale = Column(Text, nullable=False)
    overall_similarity = Column(Float, nullable=False, default=0.0)
    cited_passage_id = Column(String, ForeignKey("work_passages.id", ondelete="SET NULL"), nullable=True)
    cited_quote = Column(Text, nullable=False)
    source_scope = Column(String(32), nullable=False)
    verified = Column(Boolean, nullable=False, default=False)
    retry_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    notebook = relationship("DBNotebook", back_populates="comparisons")


class DBResearchGap(Base):
    __tablename__ = "research_gaps"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    notebook_id = Column(String, ForeignKey("notebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(300), nullable=False)
    description = Column(Text, nullable=False)
    supporting_work_ids = Column(JSON, nullable=True)
    cited_passage_id = Column(String, ForeignKey("work_passages.id", ondelete="SET NULL"), nullable=True)
    cited_quote = Column(Text, nullable=True)
    source_scope = Column(String(32), nullable=True)
    verified = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    notebook = relationship("DBNotebook", back_populates="gaps")


class DBRefinedTopic(Base):
    __tablename__ = "refined_topics"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    notebook_id = Column(String, ForeignKey("notebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    rank = Column(Integer, nullable=False)
    title = Column(String(300), nullable=False)
    hypothesis = Column(Text, nullable=False)
    method_delta = Column(Text, nullable=False)
    data_plan = Column(Text, nullable=False)
    supporting_work_ids = Column(JSON, nullable=True)
    cited_passage_id = Column(String, ForeignKey("work_passages.id", ondelete="SET NULL"), nullable=True)
    cited_quote = Column(Text, nullable=True)
    source_scope = Column(String(32), nullable=True)
    verified = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    notebook = relationship("DBNotebook", back_populates="refined_topics")


class DBChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    notebook_id = Column(String, ForeignKey("notebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    citations = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    notebook = relationship("DBNotebook", back_populates="chat_messages")


class DBExecutionEvent(Base):
    __tablename__ = "execution_events"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    notebook_id = Column(String, ForeignKey("notebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    stage = Column(String(64), nullable=False)
    status = Column(String(32), nullable=False)
    message = Column(Text, nullable=False)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    notebook = relationship("DBNotebook", back_populates="events")


class DBSession(Base):
    __tablename__ = "research_sessions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    original_query = Column(Text, nullable=False)
    status = Column(String, nullable=False, default="PENDING")
    report_markdown = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("DBUser", back_populates="sessions")
    findings = relationship("DBFinding", back_populates="session", cascade="all, delete-orphan")
    documents = relationship("DBDocument", back_populates="session", cascade="all, delete-orphan")
    logs = relationship("DBExecutionLog", back_populates="session", cascade="all, delete-orphan")
    debates = relationship("DBDebate", back_populates="session", cascade="all, delete-orphan")


class DBFinding(Base):
    __tablename__ = "findings"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String, ForeignKey("research_sessions.id", ondelete="CASCADE"), nullable=False)
    claim = Column(Text, nullable=False)
    confidence_score = Column(Numeric(5, 2), nullable=False, default=0.0)
    source_count = Column(Integer, nullable=False, default=0)
    source_quality_score = Column(Numeric(4, 2), nullable=False, default=0.0)
    verification_status = Column(String(50), nullable=False, default="INSUFFICIENT_EVIDENCE")
    consensus_rationale = Column(Text, nullable=True)
    supporting_sources = Column(JSON, nullable=True)
    contradicting_sources = Column(JSON, nullable=True)
    credibility_score = Column(Numeric(5, 2), nullable=False, default=0.0)
    reasoning_trace = Column(Text, nullable=True)
    evidence_strength = Column(Numeric(5, 2), nullable=False, default=0.0)
    cross_source_agreement = Column(Numeric(5, 2), nullable=False, default=0.0)
    recency_score = Column(Numeric(5, 2), nullable=False, default=0.0)
    contradiction_penalty = Column(Numeric(5, 2), nullable=False, default=0.0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    session = relationship("DBSession", back_populates="findings")
    citations = relationship("DBCitation", back_populates="finding", cascade="all, delete-orphan")


class DBCitation(Base):
    __tablename__ = "citations"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    finding_id = Column(String, ForeignKey("findings.id", ondelete="CASCADE"), nullable=False)
    source_title = Column(Text, nullable=False)
    source_url = Column(Text, nullable=True)
    citation_format = Column(String(20), nullable=False, default="APA")
    quote = Column(Text, nullable=True)
    authors = Column(JSON, nullable=True)
    year = Column(String(50), nullable=True)
    journal = Column(String(255), nullable=True)
    doi = Column(String(255), nullable=True)
    source_type = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    finding = relationship("DBFinding", back_populates="citations")


class DBDocument(Base):
    __tablename__ = "documents"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String, ForeignKey("research_sessions.id", ondelete="CASCADE"), nullable=False)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(50), nullable=False)
    extracted_text = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    session = relationship("DBSession", back_populates="documents")


class DBMemory(Base):
    __tablename__ = "memories"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    content = Column(Text, nullable=False)
    embedding = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("DBUser", back_populates="memories")


class DBExecutionLog(Base):
    __tablename__ = "execution_logs"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String, ForeignKey("research_sessions.id", ondelete="CASCADE"), nullable=False)
    agent_name = Column(String(100), nullable=False)
    agent_role = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    log_type = Column(String(50), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    session = relationship("DBSession", back_populates="logs")


class DBDebate(Base):
    __tablename__ = "debates"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String, ForeignKey("research_sessions.id", ondelete="CASCADE"), nullable=False)
    source_a_claim = Column(Text, nullable=False)
    source_b_claim = Column(Text, nullable=False)
    conflict_explanation = Column(Text, nullable=False)
    evidence_comparison = Column(Text, nullable=False)
    final_resolution = Column(Text, nullable=False)
    resolution_confidence = Column(Numeric(5, 2), nullable=False, default=0.0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    session = relationship("DBSession", back_populates="debates")


class DBEntity(Base):
    __tablename__ = "entities"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    notebook_id = Column(String, ForeignKey("notebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    work_id = Column(String, ForeignKey("candidate_works.id", ondelete="SET NULL"), nullable=True, index=True)
    name = Column(String(255), nullable=False)
    canonical_name = Column(String(255), nullable=False, index=True)
    entity_type = Column(String(40), nullable=False, index=True)
    supporting_quote = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class DBClaim(Base):
    __tablename__ = "claims"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    notebook_id = Column(String, ForeignKey("notebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    claim_text = Column(Text, nullable=False)
    claim_type = Column(String(40), nullable=False, default="comparison", index=True)
    confidence = Column(Float, nullable=False, default=0.0)
    status = Column(String(32), nullable=False, default="UNSUPPORTED", index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    evidence_links = relationship("DBEvidence", back_populates="claim", cascade="all, delete-orphan")


class DBEvidence(Base):
    __tablename__ = "evidence"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    claim_id = Column(String, ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True)
    passage_id = Column(String, ForeignKey("work_passages.id", ondelete="SET NULL"), nullable=True, index=True)
    work_id = Column(String, ForeignKey("candidate_works.id", ondelete="SET NULL"), nullable=True, index=True)
    verbatim_match = Column(Boolean, nullable=False, default=False)
    numeric_consistent = Column(Boolean, nullable=False, default=True)
    entailment_score = Column(Float, nullable=False, default=0.0)
    metadata_match = Column(Boolean, nullable=False, default=True)
    verdict = Column(String(32), nullable=False, default="UNSUPPORTED")
    matched_quote = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    claim = relationship("DBClaim", back_populates="evidence_links")


class DBGraphEdge(Base):
    __tablename__ = "graph_edges"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    notebook_id = Column(String, ForeignKey("notebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    source_id = Column(String(255), nullable=False, index=True)
    target_id = Column(String(255), nullable=False, index=True)
    relation_type = Column(String(64), nullable=False, index=True)
    weight = Column(Float, nullable=False, default=1.0)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class DBResearchMemory(Base):
    __tablename__ = "research_memories"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    notebook_id = Column(String, ForeignKey("notebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    memory_type = Column(String(40), nullable=False, default="note", index=True)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
