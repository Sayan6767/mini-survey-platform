# Примеры запросов

```bash
BASE=http://localhost:8000

# регистрация и вход
curl -X POST $BASE/auth/register -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"secret123"}'
TOKEN=$(curl -s -X POST $BASE/auth/login -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"secret123"}' | python -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')

# создать активный опрос сразу с вопросами
curl -X POST $BASE/surveys -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{
  "title": "Обратная связь",
  "description": "Короткий опрос",
  "status": "active",
  "questions": [
    {"text": "Вам понравилось?", "type": "single_choice", "options": [{"text": "Да"}, {"text": "Нет"}]},
    {"text": "Что понравилось?", "type": "multi_choice", "options": [{"text": "Скорость"}, {"text": "Цена"}, {"text": "Дизайн"}]},
    {"text": "Ваш комментарий", "type": "text"},
    {"text": "Ваш возраст", "type": "number"}
  ]
}'

# добавить вопрос в черновик на первую позицию
curl -X POST $BASE/surveys/1/questions -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"text": "Новый вопрос", "type": "text", "position": 1}'

# результаты и экспорт
curl -H "Authorization: Bearer $TOKEN" $BASE/surveys/1/results
curl -H "Authorization: Bearer $TOKEN" $BASE/surveys/1/export -o survey_1.csv
curl -H "Authorization: Bearer $TOKEN" "$BASE/surveys/1/responses?limit=10&offset=0&telegram_id=12345"
```

Пример ответа `/results`:
```json
{
  "survey_id": 1, "title": "Обратная связь", "total_responses": 3,
  "questions": [
    {"question_id": 1, "text": "Вам понравилось?", "type": "single_choice", "answers_count": 3,
     "options": [{"option_id": 1, "text": "Да", "count": 2, "percent": 66.67},
                 {"option_id": 2, "text": "Нет", "count": 1, "percent": 33.33}]},
    {"question_id": 4, "text": "Ваш возраст", "type": "number", "answers_count": 3,
     "stats": {"count": 3, "avg": 20.0, "min": 10.0, "max": 30.0}}
  ]
}
```
