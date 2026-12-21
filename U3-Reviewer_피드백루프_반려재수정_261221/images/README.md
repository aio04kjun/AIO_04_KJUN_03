# 49일차 그림 모음

[교안으로 돌아가기](../readme.md) · 왼쪽은 상황을 소개하는 웹툰, 오른쪽은 코드의 조건과 실행 순서를 보여 주는 구조도입니다. 그림을 누르면 원본 크기로 볼 수 있습니다.

## 전체 흐름 · 고객에게 답하기 전, 한 번 더 확인해요

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![전체 흐름 웹툰](webtoon/00-overview.png)](webtoon/00-overview.png) | [![전체 흐름 구조도](architecture/00-overview.png)](architecture/00-overview.png) |

## 1교시 · 사과 한 줄이면 충분할까요?

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![1교시 웹툰](webtoon/01-single-pass.png)](webtoon/01-single-pass.png) | [![1교시 구조도](architecture/01-single-pass.png)](architecture/01-single-pass.png) |

## 2교시 · 첫 검사는 체크리스트에 맡겨요

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![2교시 웹툰](webtoon/02-rule-gate.png)](webtoon/02-rule-gate.png) | [![2교시 구조도](architecture/02-rule-gate.png)](architecture/02-rule-gate.png) |

## 3교시 · 리뷰어가 남겨야 할 세 가지 단서

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![3교시 웹툰](webtoon/03-structured-review.png)](webtoon/03-structured-review.png) | [![3교시 구조도](architecture/03-structured-review.png)](architecture/03-structured-review.png) |

## 4교시 · 반려된 답변은 어디로 돌아갈까요?

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![4교시 웹툰](webtoon/04-feedback-loop.png)](webtoon/04-feedback-loop.png) | [![4교시 구조도](architecture/04-feedback-loop.png)](architecture/04-feedback-loop.png) |

## 5교시 · 세 번 고쳐도 기준에 못 미친다면?

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![5교시 웹툰](webtoon/05-human-review.png)](webtoon/05-human-review.png) | [![5교시 구조도](architecture/05-human-review.png)](architecture/05-human-review.png) |

## 6교시 · 마지막 답변이 가장 좋을까요?

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![6교시 웹툰](webtoon/06-best-snapshot.png)](webtoon/06-best-snapshot.png) | [![6교시 구조도](architecture/06-best-snapshot.png)](architecture/06-best-snapshot.png) |

## 7교시 · 네 건의 답변, 어디까지 검토할까요?

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![7교시 웹툰](webtoon/07-hybrid-batch.png)](webtoon/07-hybrid-batch.png) | [![7교시 구조도](architecture/07-hybrid-batch.png)](architecture/07-hybrid-batch.png) |

## 8교시 · 실제 리뷰를 넣기 전에 연습해 봐요

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![8교시 웹툰](webtoon/08-tests-cli.png)](webtoon/08-tests-cli.png) | [![8교시 구조도](architecture/08-tests-cli.png)](architecture/08-tests-cli.png) |

<details>
<summary>웹툰 원화 제작에 사용한 프롬프트</summary>

공통 지시문과 각 장면 설명을 이어서 사용했습니다. 원화 위에 한국어 제목과 설명을 별도로 조판했습니다. 구조도의 노드, 수치와 화살표는 실습 코드를 기준으로 그렸습니다.

```text
Use case: illustration-story. Horizontal 1536 by 1024 educational Korean webtoon page, FOUR equally sized rectangular illustrations in a very precise 2 by 2 grid with thin straight navy borders at the exact horizontal and vertical center. No margin. Each panel is a separate wide scene. Reading order upper left, upper right, lower left, lower right. Original contemporary Seoul customer service studio, sunlit office interior, rich nuanced Korean webcomic art, crisp navy inking, warm paper texture, soft coral, golden apricot, periwinkle and turquoise cel shading, appealing expressive relatable characters. Same duo throughout: an adult Korean support writer with straight dark chin-length bob hair, coral sweatshirt, blue lanyard; her reviewer is a small mint-and-cream hovering robot with expressive black visor face and tiny round glasses. Communicate through clear gestures, cards with little truck and parcel icons, symbolic gauges, checkmarks or warning icons. No lettering, no text, no speech bubbles, no titles, no numbers, no logos or watermarks. Captions will be added separately. Keep faces away from panel borders. Each new scene must advance the story.
```

**전체 흐름**

```text
Course overview of an answer being revised. Upper left: writer at a laptop receives a low-star complaint about a delayed parcel, creates a first draft note. Upper right: the robot carefully inspects the note with a magnifying glass and flags a flaw with a red sticky tab. Lower left: robot returns the flawed note, the writer edits it with a pen, a clean circular return arrow suggests feedback. Lower right: two possible outcomes, a checked green approved reply and a distinct amber inbox handed to a human supervisor for review. A coherent friendly progression from draft to quality checks to revisions to a final decision.
```

**1교시**

```text
Lesson one, diagnosing a one-pass answer. First: writer opens a negative customer review showing a delayed delivery truck and a parcel. Second: she types a speedy one-off response without checking it. Third: she rereads it next to the complaint and realizes the response has very little content and misses the concern and next steps, blank gaps. Fourth: reviewer robot attaches several small orange flags next to an incomplete draft while the writer looks thoughtful. No final approval yet.
```

**2교시**

```text
Lesson two, a mechanical rule checker. First: robot places an answer slip alongside a ruler to inspect its length. Second: dangerous guarantee, a money-back promise icon with a coin and a circular arrow, is crossed out in coral red. Third: the robot checks a list of icons for empathy (heart), follow-up (tiny magnifier), contact channel (headset). Fourth: writer considers a returned draft with a red flag and a short improvement checklist, holding a pen. Focus on first-pass deterministic inspection.
```

**3교시**

```text
Lesson three, structured reviewer. First: the writer shows the reviewer robot an original parcel complaint and a proposed text reply side by side. Second: robot judges the reply along three different dimensions represented by three gauges with target, heart and shield icons. Third: robot carefully fills a structured evaluation sheet with a score bar, approval indicator, flagged issue and a pen icon for instructions. Fourth: writer reading a specific revision note that points at the missing delayed-truck detail in the draft. Highlight judgment and precise advice.
```

**4교시**

```text
Lesson four, writer and reviewer loop. First: writer types a first customer support answer and passes a paper draft to the robot. Second: robot frowns, marks an incomplete area in red and returns the draft to the writer, a curved arrow pointing back to her. Third: closeup of her revising the marked sentence with a pen, referring to the robot's feedback and adding a follow-up contact icon. Fourth: the same robot examines the revised paper again, gives it a large green check, happy writer. A clear back-and-forth narrative.
```

**5교시**

```text
Lesson five, limited attempts then human handoff. First: three successive draft papers with low amber gauges accumulating by a concerned writer. Second: the reviewer robot raises a pause hand and a pause symbol when the allowed attempts run out, no green approval. Third: a senior human supervisor, adult man with glasses in a navy jacket, receives the current draft and orange issue notes, sitting down to read them. Fourth: the human supervisor returns a corrected signed reply to the writer and the robot resumes the paused workflow with a small play triangle. Make handover between people obvious.
```

**6교시**

```text
Lesson six, the best draft is not the last. First: an early imperfect draft with a modest blue quality gauge. Second: the writer inserts a much improved turquoise draft with a gold bookmark into a safe transparent file holder. Third: a new coral-colored draft has an unsafe promise with coins and a red down-arrow, while the earlier turquoise draft remains safe. Fourth: robot retrieves and displays the bookmarked turquoise best draft as the preferred candidate from a row of versions, other sheets behind it. No automatic green approval, focus on preserving a personal best.
```

**7교시**

```text
Lesson seven, two-stage screening of a batch. First: writer sorts two sources of input, shopping reviews with basket icons and film reviews with movie clapperboards. Second: close-up of simple screening machine redirecting a red-flagged incomplete reply back to a pencil for correction. Third: only the reply that cleared the first check proceeds to the robot for careful deeper comparison with the original complaint through a magnifier. Fourth: summary dashboard showing green approved replies and a separate orange folder ready for a human, with a little counter icon for reviewer calls. No fake text.
```

**8교시**

```text
Lesson eight, testing the feedback loop. First: the robot and writer set up a tabletop test bench with sample reply cards. Second: a test display shows four distinct small process examples in a two by two arrangement: instant pass, curved revision arrow then pass, amber escalation folder, bookmarked best version. Third: the writer runs a real low-star shopping review through the workflow on a laptop with a terminal-style window, abstract UI bars only. Fourth: she and the robot check the saved report showing revision history, quality score and bookmark, file save icon. Satisfied end-of-day scene.
```

</details>
