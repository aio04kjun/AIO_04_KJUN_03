import os
from dotenv import load_dotenv
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

load_dotenv()

class ResearchBrief(BaseModel):
    '''리서처가 라이터에게 넘기는 표준조사 모델'''
    topic : str = Field(min_length=1, description="조사 대상 주제")
    key_findings : list[str] = Field(default_factory=list, description="문서에서 확인된 핵심 사실 목록")
    evidence_quites : list[str] = Field(default_factory=list, description="원문에서 직접 뽑은 근거 문장")
    open_questions : list[str] = Field(default_factory=list, description="문서에 없어 추가 확인이 필요한 항목")
    confidence : float = Field(ge=0.0, le=1.0, description="제공된 자료의 충분도 (0.0~1.0)")

class ResearcherAgent:
    '''참고 문서만 근거로 구조화 리서치 노트를 출력'''
    