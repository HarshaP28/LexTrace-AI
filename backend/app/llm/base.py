"""Structured LLM interface and output schemas."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel, Field


class LlmCitationClaim(BaseModel):
    section_id: str = Field(..., min_length=1, max_length=120, description="Exact section_id from the provided <evidence> list.")
    claim_text: str = Field(..., min_length=3, max_length=1500)
    quoted_text: str = Field(
        ...,
        min_length=5,
        max_length=3500,
        description="Verbatim contiguous substring from that statutory section.",
    )


class StructuredLegalAnswer(BaseModel):
    refused: bool = Field(default=False)
    refusal_reason: str | None = Field(default=None)
    answer_markdown: str = Field(..., min_length=1, max_length=12000)
    citations: list[LlmCitationClaim] = Field(default_factory=list)


@dataclass
class LlmUsage:
    provider: str
    model_name: str
    external_used: bool
    tokens_in: int = 0
    tokens_out: int = 0


class LlmProvider(Protocol):
    name: str
    model_name: str
    is_external: bool

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> tuple[StructuredLegalAnswer, LlmUsage]: ...

    def is_available(self) -> tuple[bool, str]: ...
