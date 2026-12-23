from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 10080
    confirmation_ttl_seconds: int = 120
    mcp_issuer_url: str = "http://localhost:8000"

    class Config:
        env_file = ".env"


settings = Settings()
