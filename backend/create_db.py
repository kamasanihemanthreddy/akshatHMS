from database.database import Base,engine
from models.models import *

print("Creating database ....")

Base.metadata.create_all(engine); 