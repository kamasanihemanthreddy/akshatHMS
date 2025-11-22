import httpx
from fastapi import HTTPException, status
from config.config import settings
from argon2 import PasswordHasher
import argon2.exceptions
#chose argon2 for improved resitance against attacks
from pydantic import BaseModel
# from schema.schema import Role
from typing import Any, Dict, Union
from sqlalchemy import func
from models.models import * 
from config.config import settings
import pytz
import os, sys 
from utils.logger import setup_logger
import re 

logger = setup_logger()
ph = PasswordHasher()

async def hash_password(password: str):

    hashed_password = ph.hash(password)
    return hashed_password

async def verify_hashed_password(password:str,hashed_password: str):
    try:
        is_password_valid = ph.verify(hashed_password, password)
        return is_password_valid
    except argon2.exceptions.VerifyMismatchError:
        return False

def ist_to_utc(ist_str: str) -> datetime:
    ist = pytz.timezone("Asia/Kolkata")
    utc = pytz.utc

    ist_time = ist.localize(datetime.fromisoformat(ist_str))  # assume naive IST
    return ist_time.astimezone(utc)


def utc_to_ist(utc_time: datetime) -> str:
    utc_zone = pytz.utc
    ist_zone = pytz.timezone("Asia/Kolkata")

    # Ensure UTC time has timezone info
    if utc_time.tzinfo is None:
        utc_time = utc_zone.localize(utc_time)

    ist_time = utc_time.astimezone(ist_zone)
    return ist_time.strftime('%d %b %Y, %I:%M %p')



async def get_calories_from_api():
    try:
        headers = {
            "Content-Type": "application/json",
            "x-app-id": settings.NUTRITIONIX_API_ID,
            "x-app-key": settings.NUTRITIONIX_API_KEY
        }
        url = settings.NUTRITIONIX_URL

        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers)
            data = response.json()
            foods = data.get("foods", [])
            if foods:
                return foods[0].get("nf_calories", 0)
            else:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Failed to retrieve calories")
    except:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

def flatten_model(
    data: Union[BaseModel, Dict[str, Any]],
    parent_key: str = "",
    sep: str = "_"
) -> Dict[str, Any]:
    items = {}
    if isinstance(data, BaseModel):
        data = data.dict()

    for key, value in data.items():
        new_key = f"{key}" if parent_key else key
        if isinstance(value, BaseModel) or isinstance(value, dict):
            items.update(flatten_model(value, new_key, sep=sep))
        else:
            items[new_key] = value
    return items

def get_role_based_model_data(db,role,model_name,offset,per_page):
    try:
        if role == 'admin':
            query = db.query(model_name)
            total_count = query.count()
            user_entries = query.offset(offset).limit(per_page).all()
        
        return user_entries
    except Exception as e:
        return str(e)
    
def generate_unique_id(
    db,
    model,
    user_type: str
):
    try:
        # Prefix and column mapping config
        db_mapping = {
            'patient': {
                'prefix': settings.PATIENTID_PREFIX,  # e.g. "PAT"
                'col_name': 'patient_code',
                'regex': r'^PAT(\d{7})$'
            },
            'staff': {
                'prefix': settings.STAFF_PREFIX,  # e.g. "STF"
                'col_name': 'staff_code',
                'regex': r'^STF(\d{7})$'
            },
            'doctor': {
                'prefix': settings.DOCTOR_PREFIX,  # e.g. "DOC"
                'col_name': 'doctor_code',
                'regex': r'^DOC(\d{7})$'
            }
        }

        user_type = user_type.lower()
        if user_type not in db_mapping:
            raise ValueError(f"Unsupported user type: {user_type}")

        mapping = db_mapping[user_type]
        prefix = mapping['prefix']
        col_name = mapping['col_name']
        pattern = re.compile(mapping['regex'])

        # Query all non-null IDs
        all_ids = db.query(getattr(model, col_name)).filter(
            getattr(model, col_name).isnot(None)
        ).all()

        valid_numbers = []
        for (id_str,) in all_ids:
            if isinstance(id_str, str):
                match = pattern.match(id_str)
                if match:
                    valid_numbers.append(int(match.group(1)))

        max_number = max(valid_numbers) if valid_numbers else 0
        new_number = max_number + 1

        new_id = f"{prefix}{new_number:07d}"
        return new_id, True

    except Exception as e:
        print(f"Error generating unique ID: {e}")
        return "", False

    except Exception as e:
        exc_type, exc_obj, exc_tb = sys.exc_info()
        fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
        logger.error(exc_type, fname, exc_tb.tb_lineno)
        logger.error(str(e))
        return str(e), False


def generate_sequential_appointment_number(db):
    today = datetime.now(pytz.timezone(settings.APP_TIME_ZONE)).strftime("%Y%m%d")  # e.g., '20250804'

    # Count existing appointments for today
    count = db.query(func.count(Appointment.id))\
              .filter(func.to_char(Appointment.created_at, 'YYYYMMDD') == today)\
              .scalar()

    next_number = count + 1
    return f"{settings.APPOINTMENT_NUMBER_PREFIX}-{today}-{str(next_number).zfill(3)}"

    


