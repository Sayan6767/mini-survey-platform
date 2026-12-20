# Шпаргалка к онлайн-защите

## 1. Схема БД — что говорить
См. `docs/schema.md`. Ключевые мысли: Response/Answer разделены; multi_choice = несколько строк Answer;
`UNIQUE(survey_id, respondent_id)`; каскадное удаление; позиции вопросов хранятся в `position`.

## 2. «Добавить функцию в реальном времени»

### Флаг `required` у вопроса
1. `models.Question`: `required: Mapped[bool] = mapped_column(default=True, server_default=sa.true())`.
2. `alembic revision --autogenerate -m "question required"` -> `alembic upgrade head`.
3. `schemas.QuestionCreate/QuestionUpdate/QuestionOut`: поле `required: bool = True`.
4. `services/responses.py::submit_response`: если `a is None` и вопрос `required` -> 422; если не required — `continue`.
   Для необязательного вопроса пустой ответ допустим.
5. `services/surveys.py::build_question`: передать `required=data.required`.
6. Бот: для необязательного вопроса добавить кнопку «Пропустить» (`callback_data="skip"`), по ней `idx += 1` без ответа.
7. Тест: необязательный вопрос можно не отправлять; обязательный — 422.

### «Не больше N вариантов» для multi_choice
1. `models.Question`: `max_choices: Mapped[int | None] = mapped_column(nullable=True)` + миграция.
2. Схемы: `max_choices: int | None = Field(default=None, ge=1)`; валидатор: только для `multi_choice`.
3. `_answers_for_question`: `if q.max_choices and len(a.option_ids) > q.max_choices: raise _bad(...)`.
4. Бот: в `on_toggle` — если `len(selected) >= max_choices` и вариант не выбран -> `cb.answer("Не больше N", show_alert=True)`.
5. Тест: N+1 вариантов -> 422.

## 3. Сломанный тест
Читать падение сверху вниз: какой assert, ожидаемое vs фактическое. Частые места поломки:
процент (делитель — `answers_count`, не `total_responses`), порядок `position`, статус-коды 409/422,
забытый `Authorization`-заголовок, общее состояние между тестами (в проекте схема пересоздаётся в `autouse`-фикстуре).

## 4. SQL подсчёта результатов (`app/services/results.py`)
```sql
-- голоса по вариантам (LEFT JOIN, чтобы варианты с 0 голосов тоже попали в выдачу)
SELECT o.id, COUNT(a.id)
FROM options o
JOIN questions q ON q.id = o.question_id
LEFT JOIN answers a ON a.option_id = o.id
WHERE q.survey_id = :sid
GROUP BY o.id;

-- числовые вопросы
SELECT a.question_id, COUNT(a.id), AVG(a.number_value), MIN(a.number_value), MAX(a.number_value)
FROM answers a JOIN questions q ON q.id = a.question_id
WHERE q.survey_id = :sid AND a.number_value IS NOT NULL
GROUP BY a.question_id;

-- знаменатель для процентов: сколько респондентов ответили на вопрос
SELECT a.question_id, COUNT(DISTINCT a.response_id) FROM answers a JOIN questions q ON q.id = a.question_id
WHERE q.survey_id = :sid GROUP BY a.question_id;
```
Частые вопросы: почему `LEFT JOIN`, а не `INNER`; зачем `COUNT(DISTINCT response_id)`; почему считаем от ответивших,
а не от всех; какие индексы помогают (`answers.option_id`, `answers.question_id`, `questions.survey_id`).
