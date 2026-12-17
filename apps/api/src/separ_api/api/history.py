"""Bodies for private history lookups. None of the words belong in a query string."""

import uuid
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from separ_api.domain.text import search_words


def _searchable(value: str) -> str:
    if not any(c.isalnum() for word in search_words(value) for c in word):
        raise ValueError("Include a letter or number")
    return value


Words = Annotated[str, Field(min_length=1, max_length=200), AfterValidator(_searchable)]


class HistoryPage(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    cursor: uuid.UUID | None = None
    limit: int = Field(default=25, strict=True, ge=1, le=50)


class HistorySearch(HistoryPage):
    """A private query and the last matching record from the preceding page."""

    q: Words


class ReminderSearch(HistorySearch):
    case_id: uuid.UUID | None = None
    week: int | None = Field(default=None, ge=-52, le=52)


class CaseOptions(HistoryPage):
    """Browse open cases or match words in their titles."""

    q: Words | None = None


class OfferSearch(CaseOptions):
    """Omit q to browse. Resolve up to four checked offers independently of this page."""

    selected: list[uuid.UUID] = Field(default_factory=list, max_length=4)
