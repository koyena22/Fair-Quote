"""All config comes from environment variables. No secrets in code."""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_uri: str = "models:/fairquote@champion"
    api_key: str                      # required: the app refuses to start without it
    prediction_bucket: str = ""       # empty = don't log predictions
    band_p25: float | None = None     # override for tests; normally read from MLflow
    band_p75: float | None = None


settings = Settings()
