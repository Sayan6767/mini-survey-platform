from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://survey:survey@localhost:5432/survey"
    secret_key: str = "change-me"
    access_token_expire_minutes: int = 60
    allow_registration: bool = True
    bot_api_key: str = "change-me-bot-key"

    # bot
    bot_token: str = ""
    api_base_url: str = "http://localhost:8000"
    redis_url: str = ""


settings = Settings()
