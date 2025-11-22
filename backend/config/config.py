from pydantic_settings import BaseSettings
from dotenv import load_dotenv
from functools import lru_cache

load_dotenv(".env.example")

class Settings(BaseSettings):
    app_name: str = "Akshat HMS"
    NUTRITIONIX_API_ID: str
    NUTRITIONIX_API_KEY: str
    NUTRITIONIX_URL: str
    EXPECTED_CALORIES_PER_DAY: str
    JWT_ACCESS_SECRET:str
    JWT_REFRESH_SECRET:str
    JWT_ALGORITHM:str
    PORT: str
    PATIENTID_PREFIX:str='PAT'
    STAFF_PREFIX:str='STF'
    DOCTOR_PREFIX:str="DOC"
    ACCESS_TOKEN_EXPIRE_MINUTES:int=15
    REFRESH_TOKEN_EXPIRE_DAYS:int=7
    APP_TIME_ZONE: str = 'Asia/Kolkata'
    APPOINTMENT_NUMBER_PREFIX:str = 'APT'
    class Config:
        env_file = ".env"


@lru_cache()
def get_settings():
    return Settings()

settings = get_settings()