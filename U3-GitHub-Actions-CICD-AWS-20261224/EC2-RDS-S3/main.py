import argparse

import psycopg
from botocore.exceptions import (
    BotoCoreError,
    ClientError
)

from database import get_resource
from storage import read_s3_resource


def main():
    # 사용자 입력 처리
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--id",
        type=int,
        required=True,
        help="조회할 리소스 ID"
    )

    args = parser.parse_args()

    try:
        print("\n[1] RDS 리소스 조회 시작")
        resource = get_resource(args.id)
        if resource is None:
            print("사용 가능한 리소스가 없습니다.")
            return 1

        print("\n========== RDS 리소스 정보 ==========")
        print("ID:", resource["id"])
        print("이름:", resource["resource_name"])
        print("설명:", resource["description"])
        print("저장소:", resource["storage_type"])
        print("리전:", resource["region"])
        print("버킷:", resource["bucket_name"])
        print("객체 경로:", resource["object_key"])
        print("\n[2] S3 데이터 조회 시작")
        result = read_s3_resource(resource)

        print("\n========== S3 객체 정보 ==========")
        print("파일 크기:", result["file_size"], "bytes")
        print("파일 형식:", result["content_type"])
        print("수정 시간:", result["last_modified"])

        print("\n========== 실제 파일 내용 ==========")
        print(result["content"])
        print("\n[3] EC2 + RDS + S3 연동 성공")
        return 0

    except psycopg.Error as error:
        print("데이터베이스 오류:", error)

    except ClientError as error:
        print("AWS 오류:", error.response["Error"])

    except BotoCoreError as error:
        print("AWS 연결 오류:", error)

    except (ValueError, KeyError, LookupError) as error:
        print("설정 또는 데이터 오류:", error)

    return 1


if __name__ == "__main__":
    raise SystemExit(main())