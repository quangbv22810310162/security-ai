import base64
import hashlib
import hmac
import os


class PasswordHasher:
    algorithm = "scrypt"
    work_factor = 16384
    block_size = 8
    parallelism = 1
    key_length = 32

    def hash(self, password):
        password_bytes = self._password_bytes(password)
        salt = os.urandom(16)
        digest = hashlib.scrypt(
            password_bytes,
            salt=salt,
            n=self.work_factor,
            r=self.block_size,
            p=self.parallelism,
            dklen=self.key_length
        )
        return "$".join(
            [
                self.algorithm,
                str(self.work_factor),
                str(self.block_size),
                str(self.parallelism),
                self._encode(salt),
                self._encode(digest)
            ]
        )

    def verify(self, password, encoded_hash):
        try:
            (
                algorithm,
                work_factor,
                block_size,
                parallelism,
                salt_value,
                digest_value
            ) = encoded_hash.split("$")

            if algorithm != self.algorithm:
                return False

            salt = self._decode(salt_value)
            expected_digest = self._decode(digest_value)
            supplied_digest = hashlib.scrypt(
                self._password_bytes(password),
                salt=salt,
                n=int(work_factor),
                r=int(block_size),
                p=int(parallelism),
                dklen=len(expected_digest)
            )
            return hmac.compare_digest(
                expected_digest,
                supplied_digest
            )
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _password_bytes(password):
        return str(password).encode("utf-8")

    @staticmethod
    def _encode(value):
        return base64.urlsafe_b64encode(value).decode("ascii")

    @staticmethod
    def _decode(value):
        return base64.urlsafe_b64decode(value.encode("ascii"))
