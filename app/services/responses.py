import math

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Answer, Question, QuestionType, Respondent, Response, Survey
from app.schemas import AnswerIn, ResponseCreate

MAX_TEXT_LEN = 4000


def _bad(detail: str) -> HTTPException:
    return HTTPException(422, detail)


def already_completed(db: Session, survey_id: int, telegram_id: int) -> bool:
    return (
        db.scalar(
            select(Response.id)
            .join(Respondent, Respondent.id == Response.respondent_id)
            .where(Response.survey_id == survey_id, Respondent.telegram_id == telegram_id)
        )
        is not None
    )


def _answers_for_question(q: Question, a: AnswerIn) -> list[Answer]:
    """Проверяет ответ по правилам типа вопроса и превращает его в строки Answer."""
    if q.type == QuestionType.single_choice:
        if len(a.option_ids) != 1:
            raise _bad(f"Question {q.id}: choose exactly one option")
    elif q.type == QuestionType.multi_choice:
        if not a.option_ids:
            raise _bad(f"Question {q.id}: choose at least one option")
        if len(set(a.option_ids)) != len(a.option_ids):
            raise _bad(f"Question {q.id}: duplicate options")
    if q.type in (QuestionType.single_choice, QuestionType.multi_choice):
        valid = {o.id for o in q.options}
        if not set(a.option_ids) <= valid:
            raise _bad(f"Question {q.id}: option does not belong to this question")
        return [Answer(question_id=q.id, option_id=oid) for oid in a.option_ids]

    if q.type == QuestionType.text:
        value = (a.text or "").strip()
        if not value or len(value) > MAX_TEXT_LEN:
            raise _bad(f"Question {q.id}: text must be 1..{MAX_TEXT_LEN} characters")
        return [Answer(question_id=q.id, text_value=value)]

    # number
    if a.number is None or not math.isfinite(a.number):
        raise _bad(f"Question {q.id}: a number is required")
    return [Answer(question_id=q.id, number_value=a.number)]


def submit_response(db: Session, survey: Survey, data: ResponseCreate) -> Response:
    if already_completed(db, survey.id, data.telegram_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Survey already completed by this user")

    by_question: dict[int, AnswerIn] = {}
    valid_ids = {q.id for q in survey.questions}
    for a in data.answers:
        if a.question_id not in valid_ids:
            raise _bad(f"Question {a.question_id} does not belong to this survey")
        if a.question_id in by_question:
            raise _bad(f"Duplicate answer for question {a.question_id}")
        by_question[a.question_id] = a

    answers: list[Answer] = []
    for q in survey.questions:
        a = by_question.get(q.id)
        if a is None:
            raise _bad(f"Question {q.id} is not answered")
        answers.extend(_answers_for_question(q, a))

    respondent = db.scalar(select(Respondent).where(Respondent.telegram_id == data.telegram_id))
    if respondent is None:
        respondent = Respondent(telegram_id=data.telegram_id)
        db.add(respondent)
    if data.username:
        respondent.username = data.username

    response = Response(survey=survey, respondent=respondent, answers=answers)
    db.add(response)
    try:
        db.commit()
    except IntegrityError:
        # гонка: два параллельных запроса — UNIQUE(survey_id, respondent_id) отбивает второй
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Survey already completed by this user")
    return response
