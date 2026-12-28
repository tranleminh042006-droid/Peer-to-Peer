"""Cac ham RSA: tao khoa, doi qua lai PEM, ma hoa / giai ma khoa phien."""

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa


def _oaep():
    return padding.OAEP(
        mgf=padding.MGF1(algorithm=hashes.SHA256()),
        algorithm=hashes.SHA256(),
        label=None,
    )


class RSAUtils:

    @staticmethod
    def generate_key_pair(key_size=2048):
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=key_size)
        return private_key, private_key.public_key()

    @staticmethod
    def serialize_private_key(private_key):
        return private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode("utf-8")

    @staticmethod
    def serialize_public_key(public_key):
        return public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("utf-8")

    @staticmethod
    def load_private_key(pem_str):
        return serialization.load_pem_private_key(pem_str.encode("utf-8"), password=None)

    @staticmethod
    def load_public_key(pem_str):
        return serialization.load_pem_public_key(pem_str.encode("utf-8"))

    @staticmethod
    def encrypt(public_key, data):
        return public_key.encrypt(data, _oaep())

    @staticmethod
    def decrypt(private_key, data):
        return private_key.decrypt(data, _oaep())
