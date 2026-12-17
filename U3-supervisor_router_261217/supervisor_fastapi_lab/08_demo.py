from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import sys
from collections import Counter
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

load_dotenv( override=True)

data_path = Path(__file__).parent / "data" / "naver_shopping.txt"
if not data_path.exists():
    raise HTTPException(status_code=404, detail="data/naver_shopping.txt가 없습니다. 1교시 스크립트를 먼저 실행하세요.")

bad_reviews : list[str] = []
total_reviews = data_path.read_text(encoding="utf-8").splitlines()
for idx, line in enumerate(total_reviews, start=1):
    parts = line.split("\t", maxsplit=1)
    if len(parts) == 2 and len(parts[1].strip()) >= 15 and parts[0] in ("1","2"):
        bad_reviews.append(parts[1].strip())    

# 평점이 1점 2점이고 글자수가 15글자 이상인 리뷰만 추출 --> 총 20개
# print(len(bad_reviews), len(total_reviews))
# 부정적인 리뷰에서 랜덤으로 20개 추출
import random
random_bed_reviews_20 = random.sample(bad_reviews,20)
print(random_bed_reviews_20)
        