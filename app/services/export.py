import csv
import io
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Answer, Option, Question, Respondent, Response, Survey


def _safe(value: str) -> str:
    # защита от CSV-инъекций: ячейка, начинающаяся с = + - @, в Excel считается формулой
    return "'" + value if value[:1] in ("=", "+", "-", "@") else value


def _fmt_number(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else str(v)


def build_csv(db: Session, survey: Survey) -> str:
    """Одна строка — один респондент, один столбец — один вопрос."""
    rows = db.execute(
        select(Response.id, Respondent.telegram_id, Respondent.username, Response.completed_at)
        .join(Respondent, Respondent.id == Response.respondent_id)
        .where(Response.survey_id == survey.id)
        .order_by(Response.id)
    ).all()

    answer_rows = db.execute(
        select(Answer.response_id, Answer.question_id, Option.text, Answer.text_value, Answer.number_value)
        .join(Response, Response.id == Answer.response_id)
        .outerjoin(Option, Option.id == Answer.option_id)
        .where(Response.survey_id == survey.id)
        .order_by(Answer.id)
    ).all()

    cells: dict[tuple[int, int], list[str]] = defaultdict(list)
    for response_id, question_id, option_text, text_value, number_value in answer_rows:
        if option_text is not None:
            value = option_text
        elif text_value is not None:
            value = text_value
        elif number_value is not None:
            value = _fmt_number(number_value)
        else:
            continue
        cells[(response_id, question_id)].append(value)

    questions: list[Question] = list(survey.questions)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(
        ["response_id", "telegram_id", "username", "completed_at"]
        + [f"{q.position}. {q.text}" for q in questions]
    )
    for response_id, telegram_id, username, completed_at in rows:
        line = [response_id, telegram_id, _safe(username or ""), completed_at.isoformat()]
        for q in questions:
            line.append(_safe("; ".join(cells.get((response_id, q.id), []))))
        writer.writerow(line)
    return out.getvalue()
