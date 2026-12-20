from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models import QuestionType, SurveyStatus


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth ----------
class AuthIn(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6, max_length=64)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AdminOut(ORM):
    id: int
    username: str


# ---------- survey structure ----------
class OptionCreate(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    position: int | None = Field(default=None, ge=1)


class OptionUpdate(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=300)
    position: int | None = Field(default=None, ge=1)


class OptionOut(ORM):
    id: int
    text: str
    position: int


class QuestionCreate(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    type: QuestionType
    position: int | None = Field(default=None, ge=1)
    options: list[OptionCreate] = []

    @model_validator(mode="after")
    def options_only_for_choice(self):
        if self.type in (QuestionType.text, QuestionType.number) and self.options:
            raise ValueError("options are allowed only for single_choice / multi_choice questions")
        return self


class QuestionUpdate(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=500)
    position: int | None = Field(default=None, ge=1)


class QuestionOut(ORM):
    id: int
    text: str
    type: QuestionType
    position: int
    options: list[OptionOut]


class SurveyCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    status: SurveyStatus = SurveyStatus.draft
    questions: list[QuestionCreate] = []


class SurveyUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: SurveyStatus | None = None


class SurveyBrief(ORM):
    id: int
    title: str
    description: str
    status: SurveyStatus
    created_at: datetime


class SurveyOut(SurveyBrief):
    questions: list[QuestionOut]


# ---------- public (bot) ----------
class PublicSurveyBrief(BaseModel):
    id: int
    title: str
    description: str
    completed: bool = False


class AnswerIn(BaseModel):
    question_id: int
    option_ids: list[int] = []
    text: str | None = None
    number: float | None = Field(default=None, allow_inf_nan=False)


class ResponseCreate(BaseModel):
    telegram_id: int = Field(gt=0)
    username: str | None = Field(default=None, max_length=64)
    answers: list[AnswerIn]


class ResponseCreated(ORM):
    id: int
    survey_id: int
    completed_at: datetime


# ---------- results ----------
class OptionResult(BaseModel):
    option_id: int
    text: str
    count: int
    percent: float


class NumberStats(BaseModel):
    count: int
    avg: float | None
    min: float | None
    max: float | None


class QuestionResult(BaseModel):
    question_id: int
    text: str
    type: QuestionType
    answers_count: int  # сколько респондентов ответили на этот вопрос
    options: list[OptionResult] | None = None
    stats: NumberStats | None = None


class SurveyResults(BaseModel):
    survey_id: int
    title: str
    total_responses: int
    questions: list[QuestionResult]


# ---------- responses list ----------
class AnswerRow(ORM):
    question_id: int
    option_id: int | None
    text_value: str | None
    number_value: float | None


class ResponseItem(BaseModel):
    id: int
    telegram_id: int
    username: str | None
    completed_at: datetime
    answers: list[AnswerRow]


class ResponsePage(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[ResponseItem]
