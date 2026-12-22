---
name: pr-create
description: PR을 만들 때 사용한다. 단위 작업을 PR로 머지할 때와 예약, cron 같은 자동 실행 세션이 변경을 올릴 때가 여기에 든다.
---

# PR 생성

1. unit-task-finish 스킬의 5단계(노드 정리와 푸시)까지 끝났는지 본다. 머지 뒤 고칠 것이 남으면 이 PR에서 마저 고친다.
2. 원격의 머지는 로컬 훅을 거치지 않으므로 작업 브랜치에서 `python3 AGENTS/epistemic-rules/tools/audit.py .`를 실행하고, `AGENTS/main-merge-checks/`에 `*.py` 검사가 있으면(`_`로 시작하는 것 제외) 하나씩 `python3 -B <검사> .`로 실행한다. 위반이나 실패가 없을 때 넘어간다. 윈도우는 `python` 또는 `py`를 쓴다.
3. 본문을 파일로 쓴다. 비공개 정보를 공개 레포(레포지토리)의 PR에 적지 않는다.
   - `## 배경`: 이 PR을 부른 상황, 관련 PR과 이슈와 결정, 이해에 필요한 정보
   - `## 변경`: 바꾼 것의 목록. 크거나 영역이 갈리면 `### 소제목`으로 나눈다
   - 맨 끝에 한 줄 띄우고 `Generated with <AI 이름>`. 도구가 스스로 붙이면 더하지 않는다
4. 이 PR을 처음 보는 사람이 의도, 계기, 변경 영역을 알 수 있는지 다시 읽는다. 큰 PR이면 맥락 없는 서브에이전트에 검토를 맡긴다.
5. 만든다. 담당자는 일을 맡긴 사용자, 라벨은 브랜치 type과 같은 종류 라벨과 영역 라벨이다. 라벨이 없으면 만든다.

   `gh pr create --base main --title "<제목>" --body-file <파일> --assignee <사용자> --label <종류> --label <영역>`

6. 바로 다음 확인을 예약한다. 환경이 PR 상태 알림을 주면 그것만 쓴다. 아니면 webhook 이벤트 대기(되는 환경)와 10분 뒤 확인 예약을 함께 둔다. 예약할 도구가 없으면 사용자에게 "10분 뒤 PR 리뷰 확인을 트리거해 주세요"라고 부탁한다. 예약하지 않은 채 나중에 확인하겠다고 쓰지 않는다.
7. 그 뒤의 리뷰, 체크, 충돌, 머지는 pr-respond 스킬로 잇는다.

막히거나 예외일 때: 본문과 속성의 뜻은 [pr-workflow.md](../../../AGENTS/epistemic-rules/pr-workflow.md), 이미 낸 본문을 크게 고쳤으면 [active-review-loop.md](../../../AGENTS/epistemic-rules/pr-workflow/active-review-loop.md) "새 게시와 수정의 알림 차이".
