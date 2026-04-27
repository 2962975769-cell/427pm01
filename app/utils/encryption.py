import base64
import hashlib
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from flask import current_app


def get_encryption_key():
    key = current_app.config.get('ENCRYPTION_KEY', 'default-encryption-key-change-in-production')
    if isinstance(key, str):
        key = key.encode('utf-8')
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b'hotel_management_system_salt_2024',
        iterations=480000,
    )
    derived_key = kdf.derive(key[:32] if len(key) >= 32 else key.ljust(32, b'\0'))
    return base64.urlsafe_b64encode(derived_key)


def encrypt(data: str) -> str:
    if not data:
        return data
    fernet = Fernet(get_encryption_key())
    encrypted = fernet.encrypt(data.encode('utf-8'))
    return base64.urlsafe_b64encode(encrypted).decode('utf-8')


def decrypt(encrypted_data: str) -> str:
    if not encrypted_data:
        return encrypted_data
    try:
        fernet = Fernet(get_encryption_key())
        decoded = base64.urlsafe_b64decode(encrypted_data.encode('utf-8'))
        decrypted = fernet.decrypt(decoded)
        return decrypted.decode('utf-8')
    except Exception:
        return encrypted_data


def hash_sensitive_data(data: str, salt: str = None) -> str:
    if not data:
        return data
    if salt is None:
        salt = current_app.config.get('SECRET_KEY', 'default-salt')
    combined = f"{salt}{data}".encode('utf-8')
    return hashlib.sha256(combined).hexdigest()


def verify_sensitive_hash(data: str, stored_hash: str, salt: str = None) -> bool:
    if not data or not stored_hash:
        return False
    computed_hash = hash_sensitive_data(data, salt)
    return computed_hash == stored_hash


from sqlalchemy import TypeDecorator, String
from sqlalchemy.ext.mutable import Mutable


class EncryptedType(TypeDecorator):
    impl = String
    cache_ok = True
    
    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return encrypt(value)
    
    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return decrypt(value)
