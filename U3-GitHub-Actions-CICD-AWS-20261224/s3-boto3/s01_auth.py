# IAM Role 인증 확인
import boto3
from config import REGION


session = boto3.Session(region_name=REGION)

credentials = session.get_credentials()

if credentials is None:
    raise RuntimeError("AWS 인증 정보가 없습니다.")

print("인증 방식:", credentials.method)

sts = session.client("sts")

response = sts.get_caller_identity()

print("AWS Account:", response["Account"])
print("AWS ARN:", response["Arn"])