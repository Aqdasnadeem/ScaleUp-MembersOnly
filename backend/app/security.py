import hashlib
import base64
import os
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from .config import JWT_SECRET

N = 16384
R = 8
P = 1

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

def hash_password(password: str) -> str:
    salt = os.urandom(16)
    if hasattr(hashlib, 'scrypt'):
        h = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=N, r=R, p=P, dklen=32)
    else:
        h = hashlib.pbkdf2_hmac('sha256', password.encode("utf-8"), salt, 100000, dklen=32)
    return base64.b64encode(salt + h).decode("utf-8")

def verify_password(password: str, stored_hash: str) -> bool:
    try:
        decoded = base64.b64decode(stored_hash.encode("utf-8"))
        salt = decoded[:16]
        stored_key = decoded[16:]
        if hasattr(hashlib, 'scrypt'):
            h = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=N, r=R, p=P, dklen=32)
        else:
            h = hashlib.pbkdf2_hmac('sha256', password.encode("utf-8"), salt, 100000, dklen=32)
        return h == stored_key
    except Exception:
        return False

def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        business_id: str = payload.get("business_id")
        if business_id is None:
            raise credentials_exception
        return {"business_id": business_id}
    except jwt.PyJWTError:
        raise credentials_exception