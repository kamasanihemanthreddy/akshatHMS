from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # ── App ───────────────────────────────────────────────────────────────
    app_name:    str = "Akshat HMS"
    PORT:        str = "8000"
    APP_TIME_ZONE: str = "Asia/Kolkata"

    # ── JWT ───────────────────────────────────────────────────────────────
    JWT_ACCESS_SECRET:           str
    JWT_REFRESH_SECRET:          str
    JWT_ALGORITHM:               str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS:   int = 7

    # ── ID prefixes ───────────────────────────────────────────────────────
    PATIENTID_PREFIX:            str = "PAT"
    STAFF_PREFIX:                str = "STF"
    DOCTOR_PREFIX:               str = "DOC"
    APPOINTMENT_NUMBER_PREFIX:   str = "APT"

    # ── File storage ──────────────────────────────────────────────────────
    FILE_STORAGE_TYPE: str = "local"
    LAB_FILES_DIR:     str = "C:/Users/2078789/OneDrive - Cognizant/Desktop/learnings/HMS/backend/data"

    # ── Nutritionix (optional — not used by HMS core) ─────────────────────
    NUTRITIONIX_API_ID:          str = ""
    NUTRITIONIX_API_KEY:         str = ""
    NUTRITIONIX_URL:             str = "https://trackapi.nutritionix.com/v2"
    EXPECTED_CALORIES_PER_DAY:   str = "2000"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"          # silently ignore any extra keys in .env


@lru_cache()
def get_settings():
    return Settings()


settings = get_settings()