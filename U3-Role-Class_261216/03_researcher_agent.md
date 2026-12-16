```mermaid
flowchart LR
    Q["조사 주제 + 참고 문서"] --> R["ResearcherAgent (temperature=0)"]
    R -->|"with_structured_output"| B["ResearchBrief 객체"]
    B --> F1["key_findings (확인된 사실)"]
    B --> F2["evidence_quotes (원문 근거)"]
    B --> F3["open_questions (자료에 없는 항목)"]
    B --> F4["confidence (0.0 ~ 1.0)"]
```


### 3.2 근거 커버리지(Coverage)와 환각 차단 원칙

요청된 확인 항목이 총 $M$ 개이고, 제공된 참고 문서에서 실제 근거를 찾은 항목이 $K$ 개일 때 리서치의 근거 커버리지는 다음 식으로 계산합니다.

$$
\text{Coverage} = \frac{K}{M} \quad (M > 0,\; 0 \le K \le M)
$$

커버리지가 1.0보다 낮을 때 모델이 빈칸을 상상해서 채우면 곧바로 환각(Hallucination)이 됩니다. 리서처 프롬프트에는 **모르는 항목은 억지로 채우지 말고 `open_questions`로 빼라"** 는 규칙을 반드시 넣어야 합니다.
