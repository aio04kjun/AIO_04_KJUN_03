#파일 다운로드
from config import (
    BUCKET,
    DOWNLOAD_DIR,
    FILE_NAME,
    OBJECT_KEY,
    get_s3_client
)


s3 = get_s3_client()

DOWNLOAD_DIR.mkdir(
    parents=True,
    exist_ok=True
)

local_file = DOWNLOAD_DIR / FILE_NAME

s3.download_file(
    Bucket=BUCKET,
    Key=OBJECT_KEY,
    Filename=str(local_file)
)

print("다운로드 성공")
print("저장 위치:", local_file)

print(local_file.read_text(encoding="utf-8"))