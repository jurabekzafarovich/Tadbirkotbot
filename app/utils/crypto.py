from cryptography.fernet import Fernet
from app.core.config import settings


def _get_fernet() -> Fernet:
    key = settings.fernet_key.get_secret_value()
    return Fernet(key.encode())


def encrypt(value: str) -> bytes:
    return _get_fernet().encrypt(value.encode())


def decrypt(data: bytes) -> str:
    return _get_fernet().decrypt(data).decode()
