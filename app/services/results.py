from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Answer, Option, Question, QuestionType, Response, Survey
from app.schemas import NumberStats, OptionResult, QuestionResult, SurveyResults


def compute_results(db: Session, survey: Survey) -> SurveyResults:
    """Все подсчёты делает БД (GROUP BY). Python только раскладывает готовые числа по вопросам:
    запросов ровно 4 независимо от количества ответов."""
    sid = survey.id

    # 1) общее число завершённых прохождений
    total = db.scalar(select(func.count(Response.id)).where(Response.survey_id == sid)) or 0

    # 2) сколько респондентов ответили на каждый вопрос (знаменатель для процентов)
    answered = dict(
        db.execute(
            select(Answer.question_id, func.count(func.distinct(Answer.response_id)))
            .join(Question, Question.id == Answer.question_id)
            .where(Question.survey_id == sid)
            .group_by(Answer.question_id)
        ).all()
    )

    # 3) сколько раз выбран каждый вариант (LEFT JOIN — варианты с 0 голосов тоже попадут)
    option_counts = dict(
        db.execute(
            select(Option.id, func.count(Answer.id))
            .select_from(Option)
            .join(Question, Question.id == Option.question_id)
            .outerjoin(Answer, Answer.option_id == Option.id)
            .where(Question.survey_id == sid)
            .group_by(Option.id)
        ).all()
    )

    # 4) count / avg / min / max для числовых вопросов
    stats_rows = db.execute(
        select(
            Answer.question_id,
            func.count(Answer.id).label("cnt"),
            func.avg(Answer.number_value).label("avg_v"),
            func.min(Answer.number_value).label("min_v"),
            func.max(Answer.number_value).label("max_v"),
        )
        .join(Question, Question.id == Answer.question_id)
        .where(Question.survey_id == sid, Answer.number_value.is_not(None))
        .group_by(Answer.question_id)
    ).all()
    stats = {r.question_id: r for r in stats_rows}

    questions: list[QuestionResult] = []
    for q in survey.questions:
        n_answered = answered.get(q.id, 0)
        item = QuestionResult(question_id=q.id, text=q.text, type=q.type, answers_count=n_answered)
        if q.type in (QuestionType.single_choice, QuestionType.multi_choice):
            item.options = [
                OptionResult(
                    option_id=o.id,
                    text=o.text,
                    count=option_counts.get(o.id, 0),
                    percent=round(option_counts.get(o.id, 0) * 100 / n_answered, 2) if n_answered else 0.0,
                )
                for o in q.options
            ]
        elif q.type == QuestionType.number:
            r = stats.get(q.id)
            item.stats = (
                NumberStats(count=r.cnt, avg=round(r.avg_v, 4), min=r.min_v, max=r.max_v)
                if r
                else NumberStats(count=0, avg=None, min=None, max=None)
            )
        questions.append(item)

    return SurveyResults(survey_id=sid, title=survey.title, total_responses=total, questions=questions)
