"""Danh tinh cua may nay: cap khoa RSA luu trong data/identity de khong doi giua cac lan chay."""

import hashlib

from security.rsa_utils import RSAUtils
from storage.storage_manager import StorageManager


def generate_peer_id(public_key_pem):
    """peer_id = SHA-256 cua public key (chuoi PEM)."""
    return hashlib.sha256(public_key_pem.encode("utf-8")).hexdigest()


def generate_fingerprint(public_key_pem):
    """Cung ma bam do nhung viet dang AB:CD:... cho nguoi dung de doi chieu."""
    digest = generate_peer_id(public_key_pem).upper()
    return ":".join(digest[i:i + 2] for i in range(0, len(digest), 2))


class IdentityManager:

    def __init__(self, profile="identity", data_dir="data/identity"):
        self.storage = StorageManager(data_dir)
        self.filename = profile + ".json"
        self.private_key = None
        self.public_key = None
        self.private_key_pem = ""
        self.public_key_pem = ""

    def load_identity(self):
        """Doc khoa tu file, chua co thi tao moi roi luu lai."""
        data = self.storage.read_json(self.filename)
        if data is None:
            private_key, public_key = RSAUtils.generate_key_pair()
            data = {
                "private_key": RSAUtils.serialize_private_key(private_key),
                "public_key": RSAUtils.serialize_public_key(public_key),
            }
            self.storage.write_json(self.filename, data)

        self.private_key_pem = data["private_key"]
        self.public_key_pem = data["public_key"]
        self.private_key = RSAUtils.load_private_key(self.private_key_pem)
        self.public_key = RSAUtils.load_public_key(self.public_key_pem)

    def get_private_key(self):
        return self.private_key

    def get_public_key(self):
        return self.public_key

    def get_peer_id(self):
        return generate_peer_id(self.public_key_pem)

    def get_fingerprint(self):
        return generate_fingerprint(self.public_key_pem)
