import httpx
from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.api_client import AlreadyCompleted, ApiClient, ApiError
from bot.validators import parse_number, parse_text, toggle

router = Router()
api: ApiClient  # назначается в bot/main.py


class Taking(StatesGroup):
    answering = State()


# ---------------------------------------------------------------- helpers
async def show_surveys(message: Message, telegram_id: int) -> None:
    try:
        surveys = await api.list_surveys(telegram_id)
    except httpx.HTTPError:
        await message.answer("Сервис временно недоступен, попробуйте позже.")
        return
    if not surveys:
        await message.answer("Сейчас нет активных опросов.")
        return
    kb = InlineKeyboardBuilder()
    for s in surveys:
        mark = "✅ " if s["completed"] else ""
        kb.button(text=f"{mark}{s['title']}", callback_data=f"s:{s['id']}")
    kb.adjust(1)
    await message.answer("Выберите опрос:", reply_markup=kb.as_markup())


async def current_question(state: FSMContext) -> dict:
    data = await state.get_data()
    return data["questions"][data["idx"]]


async def ask_question(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    questions, idx = data["questions"], data["idx"]
    if idx >= len(questions):
        await finish(message, state)
        return

    q = questions[idx]
    header = f"Вопрос {idx + 1} из {len(questions)}\n\n{q['text']}"

    if q["type"] == "single_choice":
        kb = InlineKeyboardBuilder()
        for o in q["options"]:
            kb.button(text=o["text"], callback_data=f"o:{o['id']}")
        kb.adjust(1)
        await message.answer(header, reply_markup=kb.as_markup())
    elif q["type"] == "multi_choice":
        await message.answer(
            header + "\n\nМожно выбрать несколько вариантов.",
            reply_markup=multi_keyboard(q, data.get("selected", [])),
        )
    elif q["type"] == "number":
        await message.answer(header + "\n\nВведите число (например, 42 или 3.5).")
    else:
        await message.answer(header + "\n\nНапишите ответ текстом.")


def multi_keyboard(q: dict, selected: list[int]):
    kb = InlineKeyboardBuilder()
    for o in q["options"]:
        mark = "✅" if o["id"] in selected else "⬜"
        kb.button(text=f"{mark} {o['text']}", callback_data=f"t:{o['id']}")
    kb.button(text="Готово ➡️", callback_data="d")
    kb.adjust(1)
    return kb.as_markup()


async def save_and_next(message: Message, state: FSMContext, answer: dict) -> None:
    data = await state.get_data()
    await state.update_data(answers=[*data["answers"], answer], idx=data["idx"] + 1, selected=[])
    await ask_question(message, state)


async def finish(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    try:
        await api.submit(data["survey_id"], data["telegram_id"], data["username"], data["answers"])
    except AlreadyCompleted:
        await message.answer("Вы уже проходили этот опрос.")
    except (ApiError, httpx.HTTPError):
        await message.answer("Не удалось сохранить ответы. Попробуйте пройти опрос позже: /start")
    else:
        await message.answer("Спасибо! Ваши ответы сохранены 🎉")
    await state.clear()


# ---------------------------------------------------------------- handlers
@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await show_surveys(message, message.from_user.id)


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Опрос прерван. Начать заново: /start")


@router.callback_query(F.data.startswith("s:"))
async def choose_survey(cb: CallbackQuery, state: FSMContext) -> None:
    survey_id = int(cb.data[2:])
    user = cb.from_user
    surveys = await api.list_surveys(user.id)
    if any(s["id"] == survey_id and s["completed"] for s in surveys):
        await cb.answer("Вы уже проходили этот опрос.", show_alert=True)
        return
    try:
        survey = await api.get_survey(survey_id)
    except httpx.HTTPError:
        await cb.answer("Опрос недоступен.", show_alert=True)
        return

    await state.set_state(Taking.answering)
    await state.set_data(
        {
            "survey_id": survey_id,
            "telegram_id": user.id,
            "username": user.username,
            "questions": survey["questions"],
            "idx": 0,
            "answers": [],
            "selected": [],
        }
    )
    await cb.answer()
    await cb.message.answer(f"📋 {survey['title']}\n{survey['description']}".strip())
    await ask_question(cb.message, state)


@router.callback_query(Taking.answering, F.data.startswith("o:"))
async def on_single_choice(cb: CallbackQuery, state: FSMContext) -> None:
    q = await current_question(state)
    option_id = int(cb.data[2:])
    option = next((o for o in q["options"] if o["id"] == option_id), None)
    if q["type"] != "single_choice" or option is None:
        await cb.answer("Этот вопрос уже пройден.")
        return
    await cb.message.edit_text(f"{cb.message.text}\n\n✔ {option['text']}")
    await cb.answer()
    await save_and_next(cb.message, state, {"question_id": q["id"], "option_ids": [option_id]})


@router.callback_query(Taking.answering, F.data.startswith("t:"))
async def on_toggle(cb: CallbackQuery, state: FSMContext) -> None:
    q = await current_question(state)
    option_id = int(cb.data[2:])
    if q["type"] != "multi_choice" or option_id not in {o["id"] for o in q["options"]}:
        await cb.answer("Этот вопрос уже пройден.")
        return
    data = await state.get_data()
    selected = toggle(data.get("selected", []), option_id)
    await state.update_data(selected=selected)
    await cb.message.edit_reply_markup(reply_markup=multi_keyboard(q, selected))
    await cb.answer()


@router.callback_query(Taking.answering, F.data == "d")
async def on_multi_done(cb: CallbackQuery, state: FSMContext) -> None:
    q = await current_question(state)
    data = await state.get_data()
    selected = data.get("selected", [])
    if q["type"] != "multi_choice":
        await cb.answer("Этот вопрос уже пройден.")
        return
    if not selected:
        await cb.answer("Выберите хотя бы один вариант.", show_alert=True)
        return
    chosen = [o["text"] for o in q["options"] if o["id"] in selected]
    await cb.message.edit_text(f"{cb.message.text}\n\n✔ {', '.join(chosen)}")
    await cb.answer()
    await save_and_next(cb.message, state, {"question_id": q["id"], "option_ids": selected})


@router.message(Taking.answering, F.text)
async def on_text_message(message: Message, state: FSMContext) -> None:
    q = await current_question(state)
    if q["type"] == "number":
        value = parse_number(message.text)
        if value is None:
            await message.answer("Нужно число. Буквы и символы недопустимы, например: 42 или 3.5")
            return
        await save_and_next(message, state, {"question_id": q["id"], "number": value})
    elif q["type"] == "text":
        value = parse_text(message.text)
        if value is None:
            await message.answer("Ответ не может быть пустым или слишком длинным (до 4000 символов).")
            return
        await save_and_next(message, state, {"question_id": q["id"], "text": value})
    else:
        await message.answer("Пожалуйста, выберите вариант кнопкой под вопросом.")


@router.message()
async def fallback(message: Message) -> None:
    await message.answer("Нажмите /start, чтобы выбрать опрос.")
