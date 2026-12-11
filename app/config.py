from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    sandbox_mode: bool = True
    checkout_base_url: str = "https://taxhoss.com"
    api_base_url: str = "https://mcp.taxhoss.com"
    price_usd: int = 9
    checkout_ttl_minutes: int = 30

    supabase_url: str | None = None
    supabase_service_role_key: str | None = None


settings = Settings()
