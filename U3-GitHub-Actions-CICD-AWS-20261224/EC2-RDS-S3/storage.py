import boto3
from contextlib import closing


def read_s3_resource(resource: dict):
    """RDS에서 조회한 정보로 S3 파일 읽기"""

    # RDS 조회 결과에서 저장소 정보 추출
    region = resource["region"]
    bucket = resource["bucket_name"]
    object_key = resource["object_key"]
    encoding = resource["encoding"] or "utf-8"

    if resource["storage_type"] != "S3":
        raise ValueError("지원하지 않는 저장소입니다.")

    if resource["content_type"] != "text/plain":
        raise ValueError("텍스트 파일만 읽을 수 있습니다.")

    # S3 클라이언트 생성
    s3 = boto3.client(
        "s3",
        region_name=region
    )

    # S3 객체 조회
    response = s3.get_object(
        Bucket=bucket,
        Key=object_key
    )

    # 실제 파일 데이터 읽기
    with closing(response["Body"]) as body:
        if response["ContentLength"] > 5 * 1024 * 1024:
            raise ValueError("파일 크기가 5MB를 초과합니다.")

        binary_data = body.read()

    # 바이너리 데이터를 문자열로 변환
    text_data = binary_data.decode(encoding)

    return {
        "content": text_data,
        "file_size": response["ContentLength"],
        "content_type": response["ContentType"],
        "last_modified": response["LastModified"]
    }