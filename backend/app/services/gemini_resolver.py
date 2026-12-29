import os
from dataclasses import dataclass
from fastapi import HTTPException
from typing import Optional
from app.services.supabase_client import get_user_gemini_key
from app.services.encryption import decrypt_key
from app.models import User

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL")
SERVER_GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

def is_admin_email(email: str) -> bool:
    if not ADMIN_EMAIL or not email:
        return False
        
    admin_emails = {value.strip(' "\'').lower() for value in ADMIN_EMAIL.split(",")}
    address = email.strip().lower()
    return "@" in address and address in admin_emails

@dataclass(frozen=True)
class KeyOwner:
    email: str
    supabase_uid: str | None


def resolve_gemini_key(user: User | KeyOwner) -> Optional[str]:
    # 1. Admin Bypass
    if is_admin_email(user.email):
        if SERVER_GOOGLE_API_KEY:
            return SERVER_GOOGLE_API_KEY
    
    # 2. Extract Supabase UID (dynamically attached in auth_utils)
    if not hasattr(user, "supabase_uid") or not user.supabase_uid:
        return None
    
    # 3. Fetch from Supabase
    encrypted_key = get_user_gemini_key(user.supabase_uid)
    if not encrypted_key:
        return None
        
    try:
        raw_key = decrypt_key(encrypted_key)
        return raw_key
    except Exception:
        print("Saved key decryption failed")
        return None
