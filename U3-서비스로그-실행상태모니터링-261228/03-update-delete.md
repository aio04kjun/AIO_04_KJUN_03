# 3교시 | 메모 수정과 삭제

![한 행을 선택해 변경하기](flow/03-update-delete.png)

**50분 · 오늘 할 일**　번호로 메모 하나만 고치고 다른 메모 하나만 지운다.

[전체 지도](readme.md) · [환경 준비](readme.md#setup)　|　명령은 `memo_lab` 폴더에서 실행합니다.

## 1. 먼저 예상하기 · 5분

‘우유 사기’를 ‘두유 사기’로 고치려 합니다. 같은 제목이 두 개라면 어떤 값으로 구별할까요?

## 2. 필요한 이론 · 10분

U는 Update(수정), D는 Delete(삭제)입니다. 수정할 때는 새 내용과 번호가 필요하고, 삭제할 때는 번호만 필요합니다. HTML 기본 폼을 사용하므로 두 버튼 모두 POST를 보냅니다.

| 버튼 | 웹 주소 예 | SQL의 핵심 |
| --- | --- | --- |
| 수정 | POST /edit/1 | UPDATE … SET text=? WHERE id=? |
| 삭제 | POST /delete/2 | DELETE … WHERE id=? |

**WHERE가 바꿀 행을 결정합니다.** 조건을 빼면 테이블 전체가 바뀔 수 있습니다. 오늘은 실습용 메모만 다룹니다. 이 화면의 삭제에는 되돌리기가 없습니다.

## 3. 같이 실습하기 · 30분

### A. 바뀐 화면 확인 · 5분

[03_update_delete.py](memo_lab/03_update_delete.py)에서 `"editable": True`를 찾습니다. [index.html](memo_lab/index.html)에서 수정 폼의 `action`과 삭제 버튼의 `formaction`을 비교합니다. 같은 줄에서 누른 버튼에 따라 전송 주소가 바뀝니다.

### B. 두 함수 비교 · 10분

아래는 [03_update_delete.py](memo_lab/03_update_delete.py)의 마지막 두 함수입니다. SQL의 물음표와 오른쪽 값의 순서를 손가락으로 짚으세요.

```python
@app.post("/edit/{memo_id}")
def edit(memo_id: int, text: str = Form(...)):
    if not text.strip():
        raise HTTPException(400, "메모를 입력하세요.")
    query("UPDATE memos SET text=? WHERE id=?", (text.strip(), memo_id))
    print("UPDATE", memo_id, flush=True)
    return RedirectResponse("/", status_code=303)


@app.post("/delete/{memo_id}")
def delete(memo_id: int):
    query("DELETE FROM memos WHERE id=?", (memo_id,))
    print("DELETE", memo_id, flush=True)
    return RedirectResponse("/", status_code=303)
```

수정에서는 첫 번째 물음표가 내용, 두 번째가 번호입니다. 삭제에서는 번호 한 개만 전달합니다. `print`에 번호를 남겨 나중에 로그에서 어떤 메모를 처리했는지 찾습니다.

### C. CRUD 완성 · 10분

2교시 서버를 끈 뒤 같은 폴더에서 실행합니다.

```powershell
.\.venv\Scripts\python.exe -m uvicorn 03_update_delete:app --port 18500
```

1. [메모 웹](http://127.0.0.1:18500/)에서 두 메모가 보이는지 확인합니다. 중간에 합류했다면 ‘우유 사기’, ‘로그 읽기’를 먼저 등록합니다.
2. **기존 행**의 ‘우유 사기’를 ‘두유 사기’로 고치고 그 줄의 **수정**을 누릅니다.
3. ‘로그 읽기’ 행의 **삭제**를 누릅니다. 새로고침합니다.

새 DB에서 순서대로 했다면 `#1 두유 사기`만 남습니다. 위쪽 새 입력 칸에 적으면 새 번호가 생기므로 기존 줄에서 수정하세요.

### 마지막 5분은 짝과 바꿔서 실습

같은 문장을 두 번 등록한 뒤 큰 번호의 메모만 삭제하세요. 남은 번호를 짝에게 보여 주세요.

<details>
<summary>미션 확인 기준</summary>

문장이 같아도 번호가 다릅니다. 선택한 한 행만 사라지면 성공입니다.

</details>

## 4. 확인 퀴즈 · 5분

① 03_update_delete:app에서 콜론 앞과 뒤는 무엇인가요? ② 수정에서 WHERE id=?가 필요한 이유는 무엇인가요?

<details>
<summary>정답과 해설</summary>

① 앞은 03_update_delete.py, 뒤는 파일 안의 FastAPI 객체입니다. ② 선택한 한 행으로 변경 대상을 좁힙니다.

</details>

**다음 단계**　Ctrl+C로 로컬 서버를 끕니다. Docker에는 완성본 03_update_delete.py와 index.html만 넣습니다.

[← 2교시](02-create-read.md) · [목차](readme.md) · [4교시 →](04-docker.md)
