"""State schemas. Reducers (operator.add) let parallel branches append without overwriting each other."""
import operator
from typing import Annotated, TypedDict


class BriefState(TypedDict, total=False):
    request: dict                                   # {"text": "..."} or {"params": {...}}
    query: str                                      # text shown in the PDF header
    params: dict                                    # validated: city, res, weights, top_n, to, scenario
    rows: list                                      # scored hexagons (never sent to an LLM)
    ctx: dict                                       # PDF context: normalized weights, timestamp, sources, warnings
    recipients: list                                # ["fire", "water", ...]
    warnings: Annotated[list, operator.add]
    prepared: Annotated[list, operator.add]         # one per department whose PDF and email are ready
    approved: bool
    results: Annotated[list, operator.add]          # one per department: delivered | failed | rejected
    error: str
    summary: str


class SendState(TypedDict, total=False):
    """Per-department delivery loop: deliver -> (retry) -> confirm."""
    dept: str
    pdf_path: str
    message: dict                                   # from, to, subject, body (attachment is added at send time)
    attempts: int
    message_id: str
    retryable: bool
    error: str
    status: str
