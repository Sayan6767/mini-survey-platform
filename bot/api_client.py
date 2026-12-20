import httpx


class AlreadyCompleted(Exception):
    pass


class ApiError(Exception):
    pass


class ApiClient:
    def __init__(self, base_url: str, bot_key: str):
        self._http = httpx.AsyncClient(
            base_url=base_url, headers={"X-Bot-Key": bot_key}, timeout=10.0
        )

    async def list_surveys(self, telegram_id: int) -> list[dict]:
        r = await self._http.get("/public/surveys", params={"telegram_id": telegram_id})
        r.raise_for_status()
        return r.json()

    async def get_survey(self, survey_id: int) -> dict:
        r = await self._http.get(f"/public/surveys/{survey_id}")
        r.raise_for_status()
        return r.json()

    async def submit(
        self, survey_id: int, telegram_id: int, username: str | None, answers: list[dict]
    ) -> None:
        r = await self._http.post(
            f"/public/surveys/{survey_id}/responses",
            json={"telegram_id": telegram_id, "username": username, "answers": answers},
        )
        if r.status_code == 409:
            raise AlreadyCompleted()
        if r.status_code >= 400:
            raise ApiError(r.text)

    async def close(self) -> None:
        await self._http.aclose()
