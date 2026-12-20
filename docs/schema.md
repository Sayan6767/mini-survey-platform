# Схема БД

```mermaid
erDiagram
    ADMINS ||--o{ SURVEYS : "created_by (SET NULL)"
    SURVEYS ||--o{ QUESTIONS : "survey_id (CASCADE)"
    QUESTIONS ||--o{ OPTIONS : "question_id (CASCADE)"
    SURVEYS ||--o{ RESPONSES : "survey_id (CASCADE)"
    RESPONDENTS ||--o{ RESPONSES : "respondent_id (CASCADE)"
    RESPONSES ||--o{ ANSWERS : "response_id (CASCADE)"
    QUESTIONS ||--o{ ANSWERS : "question_id (CASCADE)"
    OPTIONS ||--o{ ANSWERS : "option_id (CASCADE, nullable)"

    ADMINS { int id PK
             string username UK
             string password_hash }
    SURVEYS { int id PK
              string title
              text description
              string status "draft | active"
              int created_by FK }
    QUESTIONS { int id PK
                int survey_id FK
                string text
                string type "single_choice | multi_choice | text | number"
                int position }
    OPTIONS { int id PK
              int question_id FK
              string text
              int position }
    RESPONDENTS { int id PK
                  bigint telegram_id UK
                  string username }
    RESPONSES { int id PK
                int survey_id FK
                int respondent_id FK
                datetime completed_at }
    ANSWERS { int id PK
              int response_id FK
              int question_id FK
              int option_id FK "nullable"
              text text_value "nullable"
              float number_value "nullable" }
```

Ограничение `UNIQUE(survey_id, respondent_id)` в `responses` = «один пользователь — один раз».

Почему так:
- **Response / Answer разделены**: Response — факт прохождения (кто, когда, какой опрос), Answer — отдельные значения.
- **Multi-choice** хранится как несколько строк `Answer` -> простая агрегация `COUNT(*) GROUP BY option_id`.
- **Respondent отдельно** от Response, чтобы один человек (telegram_id) мог проходить разные опросы без дублирования данных.
- **ON DELETE CASCADE**: удаление опроса чистит вопросы, варианты, ответы без ручных циклов.
