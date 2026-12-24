# EC2에 업로드한후
# uvicorn api:app --host 0.0.0.0 --reload
# 접속 : [public id]:8000/docs

from database import get_resource
from storage import read_s3_resource
from fastapi import FastAPI, HTTPException
app = FastAPI()

# 기본 접속
@app.get("/")
def root():
    return {
        "message":"AI CAMP Resource API",
        "status":"running"
    }

@app.get("/resources/{id}")
def get_resources_by_id(id:int):
    # RDS 테이블 조회
    resource = get_resource(id)
    if resource is None:
        raise HTTPException(status_code=404, detail="해당 리소스가 존재하지 않습니다.")

    return resource