"""Token danh tinh dung khi discovery: ky bang private key, kiem tra bang public key."""

import time

import jwt

from config import JWT_EXPIRE_SECONDS


class JWTHandler:

    @staticmethod
    def create_identity_token(peer_id, username, fingerprint, private_key_pem):
        now = int(time.time())
        payload = {
            "peer_id": peer_id,
            "username": username,
            "fingerprint": fingerprint,
            "iat": now,
            "exp": now + JWT_EXPIRE_SECONDS,
        }
        return jwt.encode(payload, private_key_pem, algorithm="RS256")

    @staticmethod
    def verify_identity_token(token, public_key_pem):
        """Tra ve noi dung token, hoac None neu sai chu ky / het han."""
        try:
            # leeway: cho phep dong ho 2 may lech nhau 60 giay
            return jwt.decode(token, public_key_pem, algorithms=["RS256"], leeway=60)
        except (jwt.PyJWTError, ValueError, TypeError):
            return None
