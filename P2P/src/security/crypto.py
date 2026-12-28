"""Ma hoa doi xung (Fernet) cho 1 phien chat."""

from cryptography.fernet import Fernet


class CryptoHandler:

    def __init__(self, key: bytes | None = None):
        self.key = key or Fernet.generate_key()
        self.cipher = Fernet(self.key)

    def encrypt_text(self, text: str) -> bytes:
        return self.cipher.encrypt(text.encode("utf-8"))

    def decrypt_text(self, token: bytes) -> str:
        return self.cipher.decrypt(token).decode("utf-8")

    def encrypt_bytes(self, data: bytes) -> bytes:
        return self.cipher.encrypt(data)

    def decrypt_bytes(self, token: bytes) -> bytes:
        return self.cipher.decrypt(token)
