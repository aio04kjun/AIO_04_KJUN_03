```mermaid
flowchart LR
    DATA["실제 네이버 쇼핑 1~2점 리뷰"] --> R["1. VoCResearcher (불만 유형 TOP 3 추출)"]
    R -->|"VoCBrief"| W["2. VoCWriter (개선 보고서 작성)"]
    W -->|"VoCDraft"| V["3. VoCReviewer (규칙 + 사실 검수)"]
    V -->|"반려 & 수정횟수 < max"| W
    V -->|"승인 또는 한도 도달"| OUT["최종 보고서 + JSON 이력"]
```
