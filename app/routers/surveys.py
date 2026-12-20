from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_admin
from app.models import Admin, Option, Survey, SurveyStatus
from app.schemas import (
    OptionCreate,
    OptionOut,
    OptionUpdate,
    QuestionCreate,
    QuestionOut,
    QuestionUpdate,
    SurveyBrief,
    SurveyCreate,
    SurveyOut,
    SurveyUpdate,
)
from app.services.surveys import (
    build_question,
    ensure_editable,
    get_option_or_404,
    get_question_or_404,
    get_survey_or_404,
    has_responses,
    place,
    renumber,
    validate_for_activation,
)

router = APIRouter(tags=["surveys"], dependencies=[Depends(get_current_admin)])


# ---------------- surveys ----------------
@router.post("/surveys", response_model=SurveyOut, status_code=status.HTTP_201_CREATED)
def create_survey(
    data: SurveyCreate, db: Session = Depends(get_db), admin: Admin = Depends(get_current_admin)
):
    survey = Survey(title=data.title, description=data.description, created_by=admin.id)
    for position, q in enumerate(data.questions, 1):
        survey.questions.append(build_question(q, position))
    if data.status == SurveyStatus.active:
        validate_for_activation(survey)
        survey.status = SurveyStatus.active
    db.add(survey)
    db.commit()
    return survey


@router.get("/surveys", response_model=list[SurveyBrief])
def list_surveys(
    status_: SurveyStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Survey).order_by(Survey.id).limit(limit).offset(offset)
    if status_:
        stmt = stmt.where(Survey.status == status_)
    return db.scalars(stmt).all()


@router.get("/surveys/{survey_id}", response_model=SurveyOut)
def get_survey(survey_id: int, db: Session = Depends(get_db)):
    return get_survey_or_404(db, survey_id)


@router.patch("/surveys/{survey_id}", response_model=SurveyOut)
def update_survey(survey_id: int, data: SurveyUpdate, db: Session = Depends(get_db)):
    survey = get_survey_or_404(db, survey_id)
    fields = data.model_dump(exclude_unset=True)
    if "title" in fields and fields["title"] is not None:
        survey.title = fields["title"]
    if "description" in fields and fields["description"] is not None:
        survey.description = fields["description"]
    if data.status is not None and data.status != survey.status:
        if data.status == SurveyStatus.active:
            validate_for_activation(survey)
        elif has_responses(db, survey.id):
            raise HTTPException(
                status.HTTP_409_CONFLICT, "Cannot move survey back to draft: it already has responses"
            )
        survey.status = data.status
    db.commit()
    return survey


@router.delete("/surveys/{survey_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_survey(survey_id: int, db: Session = Depends(get_db)):
    survey = get_survey_or_404(db, survey_id)
    db.delete(survey)  # вопросы, варианты, ответы удалит БД (ON DELETE CASCADE)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------- questions ----------------
@router.post(
    "/surveys/{survey_id}/questions", response_model=QuestionOut, status_code=status.HTTP_201_CREATED
)
def add_question(survey_id: int, data: QuestionCreate, db: Session = Depends(get_db)):
    survey = get_survey_or_404(db, survey_id)
    ensure_editable(db, survey)
    question = build_question(data, 0)
    survey.questions.append(question)
    place(list(survey.questions), question, data.position)
    db.commit()
    return question


@router.patch("/questions/{question_id}", response_model=QuestionOut)
def update_question(question_id: int, data: QuestionUpdate, db: Session = Depends(get_db)):
    question = get_question_or_404(db, question_id)
    if data.text is not None:
        question.text = data.text  # правка опечатки безопасна и для активного опроса
    if data.position is not None:
        ensure_editable(db, question.survey)
        place(list(question.survey.questions), question, data.position)
    db.commit()
    return question


@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_question(question_id: int, db: Session = Depends(get_db)):
    question = get_question_or_404(db, question_id)
    survey = question.survey
    ensure_editable(db, survey)
    rest = [q for q in survey.questions if q is not question]
    db.delete(question)
    renumber(rest)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------- options ----------------
@router.post(
    "/questions/{question_id}/options", response_model=OptionOut, status_code=status.HTTP_201_CREATED
)
def add_option(question_id: int, data: OptionCreate, db: Session = Depends(get_db)):
    question = get_question_or_404(db, question_id)
    if question.type.value not in ("single_choice", "multi_choice"):
        raise HTTPException(422, "Only choice questions have options")
    ensure_editable(db, question.survey)
    option = Option(text=data.text, position=0)
    question.options.append(option)
    place(list(question.options), option, data.position)
    db.commit()
    return option


@router.patch("/options/{option_id}", response_model=OptionOut)
def update_option(option_id: int, data: OptionUpdate, db: Session = Depends(get_db)):
    option = get_option_or_404(db, option_id)
    if data.text is not None:
        option.text = data.text
    if data.position is not None:
        ensure_editable(db, option.question.survey)
        place(list(option.question.options), option, data.position)
    db.commit()
    return option


@router.delete("/options/{option_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_option(option_id: int, db: Session = Depends(get_db)):
    option = get_option_or_404(db, option_id)
    question = option.question
    ensure_editable(db, question.survey)
    rest = [o for o in question.options if o is not option]
    db.delete(option)
    renumber(rest)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
