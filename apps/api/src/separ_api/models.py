"""Separ's tables. ``*_enc`` columns hold text sealed with the owner's key (``crypto``)."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    event,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from separ_api.domain.text import search_text

USER = String(128)  # Core's ids are strings such as usr_…


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {
        datetime: DateTime(timezone=True),
        uuid.UUID: UUID(as_uuid=True),
        dict[str, Any]: JSONB,
        list[str]: ARRAY(String),
    }


class Row(Base):
    __abstract__ = True

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


# ---- people's cases ------------------------------------------------------------------------------


class UserKey(Base):
    __tablename__ = "user_keys"

    user_id: Mapped[str] = mapped_column(USER, primary_key=True)
    wrapped_key: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Case(Row):
    __tablename__ = "cases"
    __table_args__ = (Index("ix_cases_owner_recent", "user_id", text("updated_at DESC"), "id"),)

    user_id: Mapped[str] = mapped_column(USER, index=True)
    kind: Mapped[str] = mapped_column(String(32))
    title_enc: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="open")
    employment_type: Mapped[str] = mapped_column(String(32), default="unknown")
    coverage: Mapped[str] = mapped_column(String(32), default="unknown")
    source: Mapped[str] = mapped_column(String(32), default="direct")  # direct, or the product that started it
    terms_enc: Mapped[str | None] = mapped_column(Text)  # the offer's pay and terms, as the person wrote them
    plan_enc: Mapped[str | None] = mapped_column(Text)  # what they want to ask for, and the message
    handover_id: Mapped[uuid.UUID | None] = mapped_column(unique=True)  # the offer another product handed over


class CaseDocument(Row):
    __tablename__ = "case_documents"
    __table_args__ = (UniqueConstraint("case_id", "version"), Index(None, "case_id", "sha256", unique=True))

    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"))
    file_id: Mapped[str] = mapped_column(String(128), unique=True)
    name_enc: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(String(128))
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32), default="uploaded")  # uploaded | parsed | failed


class Clause(Row):
    __tablename__ = "clauses"

    review_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("reviews.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(128))
    text_enc: Mapped[str] = mapped_column(Text)


class Review(Row):
    __tablename__ = "reviews"
    __table_args__ = (
        Index("ix_reviews_due", "next_attempt_at", postgresql_where=text("status IN ('queued','running')")),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("case_documents.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(USER, index=True)
    status: Mapped[str] = mapped_column(String(32), default="queued")  # queued | running | completed | failed
    error_code: Mapped[str | None] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    # when a queued review may start, or when a running one counts as abandoned
    next_attempt_at: Mapped[datetime] = mapped_column(server_default=func.now())
    counts: Mapped[dict[str, Any] | None]
    unreadable_pages: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list)
    rule_pack_version: Mapped[str | None] = mapped_column(String(32))
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    completed_at: Mapped[datetime | None]


class Flag(Row):
    __tablename__ = "flags"

    review_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("reviews.id", ondelete="CASCADE"), index=True)
    clause_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clauses.id", ondelete="CASCADE"), index=True)
    rule_id: Mapped[str] = mapped_column(String(64))
    severity: Mapped[str] = mapped_column(String(32))
    user_status: Mapped[str] = mapped_column(String(32), default="open")  # open | resolved | accepted_risk


class MissingItem(Row):
    __tablename__ = "missing_items"

    review_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("reviews.id", ondelete="CASCADE"), index=True)
    item_code: Mapped[str] = mapped_column(String(64))


class NegotiationDraft(Row):
    __tablename__ = "negotiation_drafts"

    review_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("reviews.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(USER, index=True)
    text_enc: Mapped[str] = mapped_column(Text)
    flag_ids: Mapped[list[str]]


class DismissedAdvice(Base):
    """A suggestion the person called not useful; it does not come back."""

    __tablename__ = "dismissed_advice"

    user_id: Mapped[str] = mapped_column(USER, primary_key=True)
    key: Mapped[str] = mapped_column(String(120), primary_key=True)


class OfferWeights(Base):
    """How much each part of an offer matters to a person, from 0 to 5."""

    __tablename__ = "offer_weights"

    user_id: Mapped[str] = mapped_column(USER, primary_key=True)
    weights: Mapped[dict[str, Any]]


class Letter(Row):
    __tablename__ = "letters"

    user_id: Mapped[str] = mapped_column(USER, index=True)
    kind: Mapped[str] = mapped_column(String(32))  # resignation | certificate | objection
    data_enc: Mapped[str] = mapped_column(Text)  # {"fields": …, "text": …}
    # deleting the case keeps the letter, which is the person's own
    case_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cases.id", ondelete="SET NULL"), index=True)


class UsageEntry(Row):
    """What counts towards a monthly limit. Kept apart, so deleting a case does not reset the limit."""

    __tablename__ = "usage_entries"
    __table_args__ = (Index(None, "user_id", "kind", "created_at"), UniqueConstraint("kind", "ref"))

    user_id: Mapped[str] = mapped_column(USER)
    kind: Mapped[str] = mapped_column(String(32))
    ref: Mapped[uuid.UUID]


# ---- reference data ------------------------------------------------------------------------------


class RuleSet(Row):
    """A yearly table, copied from a labour-law pack Core published and approved by two reviewers."""

    __tablename__ = "rule_sets"

    core_pack_version: Mapped[str] = mapped_column(String(64), unique=True)
    year: Mapped[int] = mapped_column(Integer, index=True)
    revision: Mapped[int] = mapped_column(Integer)
    effective_from: Mapped[date] = mapped_column(Date, index=True)
    source_ref: Mapped[str] = mapped_column(String(500))
    values: Mapped[dict[str, Any]]
    status: Mapped[str] = mapped_column(String(32), default="draft")  # draft | published | withdrawn


class Provision(Row):
    """What an answer may cite. Only a provision two reviewers approved is used."""

    __tablename__ = "provisions"

    label: Mapped[str] = mapped_column(String(255), unique=True)
    title: Mapped[str] = mapped_column(String(255))
    keywords: Mapped[list[str]]
    content: Mapped[str] = mapped_column(Text)
    text_kind: Mapped[str] = mapped_column(String(32))  # summary | official
    source: Mapped[str] = mapped_column(String(1024))
    status: Mapped[str] = mapped_column(String(32), default="draft")  # draft | published | withdrawn


class SignOff(Row):
    """One reviewer's approval. Publishing a table or a provision, or verifying a lawyer, needs two people."""

    __tablename__ = "sign_offs"
    __table_args__ = (UniqueConstraint("target_type", "target_id", "reviewer_id"),)

    target_type: Mapped[str] = mapped_column(String(32))
    target_id: Mapped[uuid.UUID]
    reviewer_id: Mapped[str] = mapped_column(USER)


class Calculation(Row):
    __tablename__ = "calculations"

    user_id: Mapped[str] = mapped_column(USER, index=True)
    calc_type: Mapped[str] = mapped_column(String(32))
    data_enc: Mapped[str] = mapped_column(Text)  # {"inputs": …, "result": …}
    rule_set_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("rule_sets.id"), index=True)
    # deleting the case keeps the calculation, which is the person's own
    case_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cases.id", ondelete="SET NULL"), index=True)


class Question(Row):
    __tablename__ = "questions"
    __table_args__ = (
        Index("ix_questions_due", "next_attempt_at", postgresql_where=text("status IN ('queued','running')")),
    )

    user_id: Mapped[str] = mapped_column(USER, index=True)
    text_enc: Mapped[str] = mapped_column(Text)
    claims_enc: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32))  # queued | running | answered | no_answer | failed
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # when a queued question may start, or when a running one counts as abandoned
    next_attempt_at: Mapped[datetime] = mapped_column(server_default=func.now())
    source: Mapped[str] = mapped_column(String(16), default="web")  # web | mcp


# ---- lawyers -------------------------------------------------------------------------------------


class Lawyer(Row):
    __tablename__ = "lawyers"
    __table_args__ = (
        Index(
            "ix_lawyers_search_text",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
            postgresql_where=text("status = 'verified'"),
        ),
    )

    user_id: Mapped[str | None] = mapped_column(USER, unique=True)  # empty once the account is erased
    full_name: Mapped[str] = mapped_column(String(255))
    bio: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(120))
    license_number: Mapped[str] = mapped_column(String(64))
    license_authority: Mapped[str] = mapped_column(String(255))
    hourly_rate_irr: Mapped[int] = mapped_column(BigInteger)
    search_text: Mapped[str] = mapped_column(Text, default="", server_default="")  # written with the row, see below
    # pending | verified | rejected | suspended | closed
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    status_reason: Mapped[str | None] = mapped_column(String(500))
    verified_at: Mapped[datetime | None]


@event.listens_for(Lawyer, "before_insert")
@event.listens_for(Lawyer, "before_update")
def _write_search_text(_mapper: Any, _connection: Any, row: Lawyer) -> None:
    row.search_text = search_text(row.full_name, row.city, row.bio, row.license_authority)


class Consultation(Row):
    __tablename__ = "consultations"
    __table_args__ = (CheckConstraint("end_time > start_time", name="time_order"),)

    lawyer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lawyers.id"), index=True)
    user_id: Mapped[str] = mapped_column(USER, index=True)
    start_time: Mapped[datetime]
    end_time: Mapped[datetime]
    status: Mapped[str] = mapped_column(String(32), default="requested")  # requested | confirmed | declined | cancelled
    price_irr: Mapped[int] = mapped_column(BigInteger)
    notes_enc: Mapped[str | None] = mapped_column(Text)
    # the case the person asked to share once the lawyer accepts
    share_case_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cases.id", ondelete="SET NULL"), index=True)


class CaseShare(Row):
    __tablename__ = "case_shares"
    __table_args__ = (
        Index("uq_case_shares_live", "case_id", "lawyer_id", unique=True, postgresql_where=text("revoked_at IS NULL")),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    lawyer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lawyers.id"), index=True)
    consultation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("consultations.id"), index=True)
    user_id: Mapped[str] = mapped_column(USER, index=True)
    scope: Mapped[str] = mapped_column(String(16))  # summary | selected | full
    document_ids: Mapped[list[str]] = mapped_column(default=list)
    allow_download: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime]
    grant_id: Mapped[str | None] = mapped_column(String(128), index=True)
    no_conflict_at: Mapped[datetime | None]
    revoked_at: Mapped[datetime | None]
    revoke_reason: Mapped[str | None] = mapped_column(String(32))


class Opinion(Row):
    """What a lawyer the case was shared with says about one finding. The note is sealed with the owner's key."""

    __tablename__ = "opinions"
    __table_args__ = (UniqueConstraint("flag_id", "lawyer_id"),)

    flag_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flags.id", ondelete="CASCADE"))
    lawyer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lawyers.id"), index=True)
    verdict: Mapped[str] = mapped_column(String(16))  # agree | disagree | depends
    note_enc: Mapped[str | None] = mapped_column(Text)


class ShareAccess(Row):
    __tablename__ = "share_accesses"

    share_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("case_shares.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(32))  # opened | document | download
    document_id: Mapped[uuid.UUID | None]


class ShareApproval(Base):
    """An approval Separ asked Core for, tied to the exact arguments the person was shown."""

    __tablename__ = "share_approvals"

    approval_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[str] = mapped_column(USER, index=True)
    agent: Mapped[str] = mapped_column(String(128))
    payload_hash: Mapped[str] = mapped_column(String(64))
    used_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


# ---- reminders and news from other products --------------------------------------------------------


class Reminder(Row):
    """A date the person set, or something another product reported about them. News holds ids and dates only."""

    __tablename__ = "reminders"

    user_id: Mapped[str] = mapped_column(USER, index=True)
    kind: Mapped[str] = mapped_column(String(32))  # deadline | offer_stage | offer_accepted
    topic: Mapped[str | None] = mapped_column(String(32))  # what a deadline is about
    note_enc: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(32), default="separ")  # the product that reported it
    ref: Mapped[str | None] = mapped_column(String(128), index=True)
    occurred_at: Mapped[datetime | None]
    due_on: Mapped[date | None] = mapped_column(Date)
    remind_on: Mapped[date | None] = mapped_column(Date, index=True)
    schedule_history: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default="[]")
    status: Mapped[str] = mapped_column(String(16), default="open")  # open | done
    notified_at: Mapped[datetime | None]
    case_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)


class LinkedApplication(Base):
    """Whose job application a Core application id is, as Jooya reported it for someone who uses Separ."""

    __tablename__ = "linked_applications"

    application_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[str] = mapped_column(USER, index=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


# ---- plumbing ------------------------------------------------------------------------------------


class OrgPlan(Base):
    """Limits read from Core, dropped when ``core.entitlement.changed`` arrives."""

    __tablename__ = "org_plans"

    org_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    limits: Mapped[dict[str, Any]]
    fetched_at: Mapped[datetime] = mapped_column(server_default=func.now())


class RateWindow(Base):
    """How often a person or a company did something in the last minute. In the database, so that every replica
    counts together."""

    __tablename__ = "rate_windows"

    key: Mapped[str] = mapped_column(String(160), primary_key=True)
    started_at: Mapped[datetime]
    count: Mapped[int] = mapped_column(Integer)


class AgentCall(Base):
    """A call of a tool that changes something, by a hash of its key, so that it acts once. See ``mcp_once``."""

    __tablename__ = "agent_calls"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(USER, index=True)
    call: Mapped[str] = mapped_column(String(64))  # a hash of the tool and its values
    answer: Mapped[str | None] = mapped_column(Text)  # locked with the key; empty while it is not known
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)


class CoreCleanup(Row):
    """A file or grant to remove from Core. Written with the local deletion, retried until Core confirms."""

    __tablename__ = "core_cleanups"

    kind: Mapped[str] = mapped_column(String(16))  # file | grant
    ref: Mapped[str] = mapped_column(String(128))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)


class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    __table_args__ = (Index("ix_outbox_events_unpublished", "seq", postgresql_where=text("published_at IS NULL")),)

    seq: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    topic: Mapped[str] = mapped_column(String(128))
    key: Mapped[str] = mapped_column(String(128))
    event: Mapped[dict[str, Any]]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    published_at: Mapped[datetime | None]
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    retry_at: Mapped[datetime | None]
    refused_at: Mapped[datetime | None]  # it will never be sent; ``error`` says why
    error: Mapped[str | None] = mapped_column(String(200))


class OpenWork(Base):
    """Something owed that could not be done yet. See ``open_work``."""

    __tablename__ = "open_work"

    id: Mapped[str] = mapped_column(String(200), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))  # event | result | notice | usage
    body: Mapped[dict[str, Any]]
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    next_try_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
    refused_at: Mapped[datetime | None]
    error: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ProcessedEvent(Base):
    __tablename__ = "processed_events"

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    processed_at: Mapped[datetime] = mapped_column(server_default=func.now())
