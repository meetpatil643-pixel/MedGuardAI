"""One bearer token per patient. Only the token's hash is stored."""
import hashlib
import os
import secrets
import uuid

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from database import store
from services.responses import ApiError

bearer = HTTPBearer(auto_error=False)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def register(x_signup_key: str | None = Header(None)) -> dict:
    required = os.getenv("MEDIGUARD_SIGNUP_KEY")
    if required and not secrets.compare_digest((x_signup_key or "").encode(), required.encode()):
        raise ApiError(401, "unauthorized", "Valid X-Signup-Key header required")
    patient_id, token = uuid.uuid4().hex, secrets.token_urlsafe(32)
    store.add_patient(patient_id, _hash(token))
    return {"patient_id": patient_id, "token": token}


def current_patient(cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    patient = store.patient_for(_hash(cred.credentials)) if cred else None
    if not patient:
        raise ApiError(401, "unauthorized", "Valid bearer token required")
    return patient
