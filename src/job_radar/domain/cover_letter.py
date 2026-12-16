from pydantic import BaseModel, ConfigDict, Field


class CoverLetter(BaseModel):
    model_config = ConfigDict(frozen=True)

    text: str | None = Field(None, description="Текст сопроводительного письма")
    relevant: bool = Field(True, description="Релевантность вакансии")
    reason: str | None = Field(None, description="Причина нерелевантности вакансии")
