#S3 파일 목록 조회
from zoneinfo import ZoneInfo

from config import BUCKET, get_s3_client


s3 = get_s3_client()

paginator = s3.get_paginator("list_objects_v2")

pages = paginator.paginate(
    Bucket=BUCKET
)

count = 0

for page in pages:

    for obj in page.get("Contents", []):

        count += 1

        modified = obj["LastModified"].astimezone(
            ZoneInfo("Asia/Seoul")
        )

        print("파일 경로:", obj["Key"])
        print("파일 크기:", obj["Size"], "bytes")
        print("수정 시간:", modified)
        print("-" * 50)

print("전체 파일 수:", count)