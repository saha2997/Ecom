from shared_core.database import DatabaseHelper
from src.config import settings

db_helper = DatabaseHelper(settings.DATABASE_URL)
get_db = db_helper.get_db_session
