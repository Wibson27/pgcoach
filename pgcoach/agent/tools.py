"""Pydantic schemas the LLM's structured output is forced into."""

from pydantic import BaseModel, Field


class ProposedIndex(BaseModel):
    table: str = Field(description="Bare table name, no schema prefix.")
    columns: list[str] = Field(description="Columns in index-key order.")
    ddl: str = Field(
        description=(
            "Full CREATE INDEX statement. "
            "Example: CREATE INDEX ON events (user_id, created_at);"
        )
    )
    rationale: str = Field(description="One sentence, what plan node this fixes.")


class ProposedIndexes(BaseModel):
    proposals: list[ProposedIndex] = Field(default_factory=list, max_length=3)
