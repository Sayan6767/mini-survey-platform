"""Эндпоинты для Telegram-бота. Закрыты общим ключом X-Bot-Key, JWT администратора не нужен."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import verify_bot_key
from app.models import Respondent, Response, Survey, SurveyStatus
from app.schemas import PublicSurveyBrief, ResponseCreate, ResponseCreated, SurveyOut
from app.services.responses import submit_response

router = APIRouter(prefix="/public", tags=["bot"], dependencies=[Depends(verify_bot_key)])


def _active_survey_or_404(db: Session, survey_id: int) -> Survey:
    survey = db.get(Survey, survey_id)
    if survey is None or survey.status != SurveyStatus.active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Survey not found")
    return survey


@router.get("/surveys", response_model=list[PublicSurveyBrief])
def list_active_surveys(telegram_id: int | None = Query(default=None), db: Session = Depends(get_db)):
    surveys = db.scalars(
        select(Survey).where(Survey.status == SurveyStatus.active).order_by(Survey.id)
    ).all()
    done: set[int] = set()
    if telegram_id is not None:
        done = set(
            db.scalars(
                select(Response.survey_id)
                .join(Respondent, Respondent.id == Response.respondent_id)
                .where(Respondent.telegram_id == telegram_id)
            )
        )
    return [
        PublicSurveyBrief(id=s.id, title=s.title, description=s.description, completed=s.id in done)
        for s in surveys
    ]


@router.get("/surveys/{survey_id}", response_model=SurveyOut)
def get_active_survey(survey_id: int, db: Session = Depends(get_db)):
    return _active_survey_or_404(db, survey_id)


@router.post(
    "/surveys/{survey_id}/responses", response_model=ResponseCreated, status_code=status.HTTP_201_CREATED
)
def create_response(survey_id: int, data: ResponseCreate, db: Session = Depends(get_db)):
    survey = _active_survey_or_404(db, survey_id)
    return submit_response(db, survey, data)
