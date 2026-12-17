import hashlib


def calculate_sha256(file_content: bytes) -> str:
    if not file_content:
        raise ValueError("File content cannot be empty")

    return hashlib.sha256(file_content).hexdigest()
