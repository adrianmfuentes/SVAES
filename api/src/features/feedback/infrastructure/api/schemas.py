"""Respuestas HTTP de feedback."""
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from shared.infrastructure.http.schemas import ResponseModel


class FeedbackStatusResponse(ResponseModel):
    status: str


class PublicFeedback(ResponseModel):
    name: str
    rating: int
    comments: str
    created_at: str
