import os
import secrets

from dotenv import load_dotenv

load_dotenv()

configured_secret = os.getenv("JWT_SECRET_KEY", "").strip()
JWT_SECRET_KEY = (
    configured_secret
    if len(configured_secret) >= 32 and not configured_secret.startswith("replace-")
    else secrets.token_urlsafe(64)
)
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]