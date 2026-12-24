# 공통으로 사용할 s3 설정
from pathlib import Path

import boto3


# AWS 기본 설정
REGION = "ap-northeast-2"

BUCKET = "aio04-kjun-bucket"

# 프로젝트 기본 경로
BASE_DIR = Path(__file__).resolve().parent

# 파일 저장 경로
UPLOAD_DIR = BASE_DIR / "uploads"
DOWNLOAD_DIR = BASE_DIR / "downloads"

# 테스트 파일
FILE_NAME = "python_test.txt"

# S3 객체 경로
OBJECT_KEY = f"python/{FILE_NAME}"


def get_s3_client():
    return boto3.client(
        "s3",
        region_name=REGION
    )