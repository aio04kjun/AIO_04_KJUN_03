#파일 무결성 검사
import hashlib

from config import (
    UPLOAD_DIR,
    DOWNLOAD_DIR,
    FILE_NAME
)


def calculate_sha256(path):

    with path.open("rb") as file:
        return hashlib.file_digest(
            file,
            "sha256"
        ).hexdigest()


original = UPLOAD_DIR / FILE_NAME
downloaded = DOWNLOAD_DIR / FILE_NAME

original_hash = calculate_sha256(original)
download_hash = calculate_sha256(downloaded)

print("원본 SHA256:", original_hash)
print("다운로드 SHA256:", download_hash)

if original_hash == download_hash:
    print("SUCCESS : 파일 일치")
else:
    raise RuntimeError("파일 불일치")