from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response as HttpResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.deps import get_current_admin
from app.models import Respondent, Response
from app.schemas import ResponseItem, ResponsePage, SurveyResults
from app.services.export import build_csv
from app.services.results import compute_results
from app.services.surveys import get_survey_or_404

router = APIRouter(prefix="/surveys", tags=["results"], dependencies=[Depends(get_current_admin)])


@router.get("/{survey_id}/results", response_model=SurveyResults)
def survey_results(survey_id: int, db: Session = Depends(get_db)):
    return compute_results(db, get_survey_or_404(db, survey_id))


@router.get("/{survey_id}/export")
def export_csv(survey_id: int, db: Session = Depends(get_db)):
    survey = get_survey_or_404(db, survey_id)
    content = "\ufeff" + build_csv(db, survey)  # BOM, чтобы Excel правильно открыл кириллицу
    return HttpResponse(
        content=content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="survey_{survey_id}.csv"'},
    )


@router.get("/{survey_id}/responses", response_model=ResponsePage)
def list_responses(
    survey_id: int,
    telegram_id: int | None = Query(default=None, description="фильтр по пользователю"),
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    get_survey_or_404(db, survey_id)
    conditions = [Response.survey_id == survey_id]
    if telegram_id is not None:
        conditions.append(Respondent.telegram_id == telegram_id)

    total = db.scalar(
        select(func.count(Response.id)).join(Respondent).where(*conditions)
    ) or 0
    responses = db.scalars(
        select(Response)
        .join(Respondent)
        .where(*conditions)
        .options(selectinload(Response.answers), selectinload(Response.respondent))
        .order_by(Response.id)
        .limit(limit)
        .offset(offset)
    ).all()
    items = [
        ResponseItem(
            id=r.id,
            telegram_id=r.respondent.telegram_id,
            username=r.respondent.username,
            completed_at=r.completed_at,
            answers=r.answers,
        )
        for r in responses
    ]
    return ResponsePage(total=total, limit=limit, offset=offset, items=items)
