from fastapi import HTTPException, status
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models import CHOICE_TYPES, Option, Question, Response, Survey, SurveyStatus
from app.schemas import QuestionCreate


def get_survey_or_404(db: Session, survey_id: int) -> Survey:
    survey = db.get(Survey, survey_id)
    if survey is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Survey not found")
    return survey


def get_question_or_404(db: Session, question_id: int) -> Question:
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    return question


def get_option_or_404(db: Session, option_id: int) -> Option:
    option = db.get(Option, option_id)
    if option is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Option not found")
    return option


def has_responses(db: Session, survey_id: int) -> bool:
    return bool(db.scalar(select(exists().where(Response.survey_id == survey_id))))


def ensure_editable(db: Session, survey: Survey) -> None:
    """Структуру опроса (вопросы, варианты, порядок) можно менять только пока он draft
    и на него ещё никто не ответил — иначе сломаются уже собранные ответы."""
    if survey.status == SurveyStatus.active or has_responses(db, survey.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Survey structure can be changed only while it is a draft without responses",
        )


def build_question(data: QuestionCreate, position: int) -> Question:
    return Question(
        text=data.text,
        type=data.type,
        position=position,
        options=[Option(text=o.text, position=i) for i, o in enumerate(data.options, 1)],
    )


def place(items: list, item, position: int | None) -> None:
    """Ставит item на позицию `position` (с 1) среди items и перенумеровывает всех подряд 1..n.
    position=None — в конец."""
    rest = [i for i in items if i is not item]
    index = len(rest) if position is None else max(0, min(position - 1, len(rest)))
    rest.insert(index, item)
    for n, it in enumerate(rest, 1):
        it.position = n


def renumber(items: list) -> None:
    for n, it in enumerate(items, 1):
        it.position = n


def validate_for_activation(survey: Survey) -> None:
    problems = []
    if not survey.questions:
        problems.append("survey has no questions")
    for q in survey.questions:
        if q.type in CHOICE_TYPES and len(q.options) < 2:
            problems.append(f"question '{q.text}' needs at least 2 options")
    if problems:
        raise HTTPException(422, "; ".join(problems))
