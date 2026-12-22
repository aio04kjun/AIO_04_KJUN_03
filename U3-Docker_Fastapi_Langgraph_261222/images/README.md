# 50일차 그림 모음

[교안으로 돌아가기](../readme.md) · 그림을 선택하면 원본 크기로 볼 수 있습니다.

## 전체 흐름 · 한 번 만든 리뷰 서비스를 어디서든 실행하려면?

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![전체 흐름 웹툰](webtoon/00-overview.png)](webtoon/00-overview.png) | [![전체 흐름 구조도](architecture/00-overview.png)](architecture/00-overview.png) |

컨테이너를 새로 만들어도 네 요청의 상태 코드와 JSON이 모두 같을까요?

## 1교시 · 내 노트북에서는 잘 됐는데…

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![1교시 웹툰](webtoon/01-engine.png)](webtoon/01-engine.png) | [![1교시 구조도](architecture/01-engine.png)](architecture/01-engine.png) |

클라이언트와 서버 버전이 함께 보이면 엔진 연결까지 확인한 것입니다.

## 2교시 · 무조건 환불하겠다는 답변, 보내도 될까요?

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![2교시 웹툰](webtoon/02-graph.png)](webtoon/02-graph.png) | [![2교시 구조도](architecture/02-graph.png)](architecture/02-graph.png) |

문제가 없으면 마지막 기회에도 승인합니다. 해결하지 못한 경우에만 한도를 따집니다.

## 3교시 · 리뷰와 초안을 어디로 보내죠?

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![3교시 웹툰](webtoon/03-api.png)](webtoon/03-api.png) | [![3교시 구조도](architecture/03-api.png)](architecture/03-api.png) |

먼저 HTTP 코드로 요청 처리를 확인한 뒤 JSON의 status로 답변 승인을 판단합니다.

## 4교시 · 상자에 담기 전에 네 가지를 시험해요

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![4교시 웹툰](webtoon/04-local.png)](webtoon/04-local.png) | [![4교시 구조도](architecture/04-local.png)](architecture/04-local.png) |

검사 횟수가 1과 2인 승인을 구분해야 재작성 경로를 검증할 수 있습니다.

## 5교시 · 이 상자에 꼭 들어갈 파일은 무엇일까요?

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![5교시 웹툰](webtoon/05-dockerfile.png)](webtoon/05-dockerfile.png) | [![5교시 구조도](architecture/05-dockerfile.png)](architecture/05-dockerfile.png) |

빌드할 때 읽는 파일 5개와 이미지의 /app 안에 복사할 파일 3개를 구분합니다.

## 6교시 · 설계도가 실행 이미지가 되는 순간

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![6교시 웹툰](webtoon/06-build.png)](webtoon/06-build.png) | [![6교시 구조도](architecture/06-build.png)](architecture/06-build.png) |

빌드가 성공하면 이미지를 사용할 수 있습니다. API 서버는 7교시에서 시작합니다.

## 7교시 · 내 PC의 18550번에서 어디로 연결될까요?

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![7교시 웹툰](webtoon/07-port.png)](webtoon/07-port.png) | [![7교시 구조도](architecture/07-port.png)](architecture/07-port.png) |

-p 127.0.0.1:18550:8000   →   호스트 포트는 18550, 내부 포트는 8000입니다.

## 8교시 · 새 상자로 바꿔도 결과가 같을까요?

| 4컷 웹툰 | 아키텍처 |
| --- | --- |
| [![8교시 웹툰](webtoon/08-parity.png)](webtoon/08-parity.png) | [![8교시 구조도](architecture/08-parity.png)](architecture/08-parity.png) |

입력 오류 422도 양쪽에서 같은 이유로 반환되면 테스트에 통과합니다.

<details>
<summary>웹툰 원화 생성 프롬프트</summary>

공통 지시문과 장면 설명을 이어서 사용했습니다. 한국어 제목과 컷별 대사는 원화와 함께 별도로 조판했습니다. 구조도는 코드의 실제 경로와 검증한 값에 맞춰 그렸습니다.

```text
Use case: illustration-story. A landscape 1536 x 1024 Korean educational webtoon, four equal rectangular panels in a precise two-by-two grid separated by thin navy lines at the exact horizontal and vertical centers, NO margins, each image in its own quadrant. Reading order upper left, upper right, lower left, lower right. Original adult Korean software engineer, short black bob, coral sweatshirt, blue lanyard and her friendly mint-and-cream hovering reviewer robot with little glasses and black visor face. Luminous Seoul tech studio, warm apricot daylight, crisp navy linework, expressive faces, detailed modern manhwa, mint, sky blue, coral, sunny yellow, cel-shaded, tactile paper. The small blue shipping container is a visual metaphor for a running app. Vary framing, use expressive gestures and simple pictograms on screens. No writing, no letters or numbers, no speech bubbles, no captions, no brands, no watermarks. Text added later. Faces well clear of borders.
```

**전체 흐름**

```text
Overview, from a review service on a laptop to deployment. 1) The developer and robot review two illustrated customer cards, damaged parcel complaint and checked reply, at a laptop. 2) She connects robot review workflow to an API doorway, request envelope in and reply out. 3) On a workbench they pack the little app and its dependencies from a blueprint into a blue shipping container. 4) Happy developer compares matching green checkmarked results from laptop and running container on two side-by-side displays.
```

**1교시**

```text
Lesson 1. An app works on one computer only. 1) Green smiling screen on developer's laptop. 2) Another computer shows a missing puzzle piece and a red warning, surprised engineer. 3) Robot holds up one blueprint showing all required puzzle pieces assembled with the app. 4) Two identical little blue container instances built from one blueprint, each independently glowing with its own green power light on the workbench.
```

**2교시**

```text
Lesson 2, a feedback loop. 1) Owner brings a damaged parcel complaint to the robot, developer writes a draft response. 2) Reviewer robot notices missing details in the draft with magnifier and red pen. 3) Robot hands back a marked slip with a curved arrow, developer adds a headset contact icon and a heart to it. 4) Green approved reply and a separate amber folder for human handoff, side by side on workbench.
```

**3교시**

```text
Lesson 3, sending requests to an API for review. 1) Engineer preparing a little envelope holding a complaint and a draft, both as pictograms. 2) Close-up of robot receiving the envelope through an office service window. 3) Robot inspects a form, notices one empty field, marks it with a red warning. 4) A complete form returned to the developer as a structured grid card with a green check, gauge, and pencil.
```

**4교시**

```text
Lesson 4, testing locally before shipping. 1) Engineer and robot plug a test bench directly into a laptop, shipping box left unopened. 2) One correct reply zooms straight to a green check. 3) A flagged card goes back through a curved feedback arrow and emerges corrected. 4) Robot diverts unresolved amber card to a human review tray, engineer checks a malformed envelope is stopped at a red gate.
```

**5교시**

```text
Lesson 5, designing a container recipe. 1) The developer sorts small software puzzle blocks in an ordered tray. 2) The robot keeps a key, a bulky old toolbox and scraps OUTSIDE the selected shipping carton. 3) The engineer draws a blueprint showing stacked blue layers, base, blocks, application in that order. 4) Close up on a tidy open box containing just the app and required parts and a play button at the front.
```

**6교시**

```text
Lesson 6, building an image. 1) Engineer sends a blueprint and a tiny folder of selected app files into a compact desktop factory machine. 2) Close-up stacking blue platform, small puzzle pieces, application on top layer. 3) Machine ejects a pristine blue master cube with a blank hanging tag, no writing. 4) Robot scans the cube with a magnifying glass next to a monitor displaying layer icons and a green check, no running application yet.
```

**7교시**

```text
Lesson 7, running a container and mapping a port. 1) Robot lowers a master blue cube onto an activation platform. 2) A blue corrugated miniature shipping container opens with a green running indicator and a little web service inside. 3) Engineer connects a single mint cable from an outer port on her laptop to the port inside the container, closeup. 4) An envelope travels along the cable back to a laptop with a green checked reply, delighted developer.
```

**8교시**

```text
Lesson 8, parity and clean re-run. 1) Developer places identical test envelopes into two paths, a laptop and a blue running container. 2) Robot compares two matching sets of checkmarked reply cards side by side. 3) Engineer powers down and removes one old container while keeping a separate blue master cube on a shelf. 4) A fresh blue container is running with the same green checks at sunset, robot and engineer high-five.
```

</details>
