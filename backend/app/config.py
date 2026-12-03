import os
import datetime as dt

# Configuration settings for backend app
JWT_SECRET = os.environ.get("JWT_SECRET", "test-secret-not-used-anywhere-else")
jwt_secret = JWT_SECRET  # alias for lowercase compatibility
TOKEN_MINUTES = int(os.environ.get("TOKEN_MINUTES", "60"))
UPLOAD_DIR = os.environ.get("UPLOAD_DIR", "uploads")
BAD_ROW_LIMIT = 0.20
ERROR_REPORT_MAX = 50

# Date validation configurations (required by cleaning.py)
DATE_MIN = dt.date(2020, 1, 1)
DATE_MAX_DAYS_AHEAD = 365

def today_local():
    return dt.date.today()
