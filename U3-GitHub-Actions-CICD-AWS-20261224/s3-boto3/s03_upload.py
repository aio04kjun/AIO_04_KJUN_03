# 파일 업로드
from config import (
    BUCKET,
    UPLOAD_DIR,
    FILE_NAME,
    OBJECT_KEY,
    get_s3_client
)


s3 = get_s3_client()

local_file = UPLOAD_DIR / FILE_NAME

if not local_file.is_file():
    raise FileNotFoundError(local_file)


s3.upload_file(
    Filename=str(local_file),
    Bucket=BUCKET,
    Key=OBJECT_KEY,
    ExtraArgs={
        "ContentType": "text/plain; charset=utf-8"
    }
)

response = s3.head_object(
    Bucket=BUCKET,
    Key=OBJECT_KEY
)

print("업로드 성공")
print("Bucket:", BUCKET)
print("Key:", OBJECT_KEY)
print("Size:", response["ContentLength"])