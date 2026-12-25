---
name: unit-task-finish
description: 작업 브랜치의 일을 마칠 때, 머지 결정을 물을 때, main에 머지하거나 워크트리와 브랜치를 정리할 때, main에 직접 올라간 커밋을 찾았을 때 사용한다.
---

# 단위 작업의 종료

아래 `unit_task.py`는 `python3 AGENTS/epistemic-rules/tools/unit_task.py`다(윈도우는 `python` 또는 `py`). 브랜치를 소유한 노드에서만 밟는다. 그 하위 노드는 `[x]` 마크와 커밋으로 끝나고 따로 머지하지 않는다.

1. `git diff main...HEAD`를 훑는다. 모든 줄이 목표에 걸리는지, 남긴 것이 없는지, 의미 단위 하나인지(여럿을 묶었으면 착수 노드의 설명에 묶은 이유가 있는지) 본다. `git log --reverse --first-parent --stat --format=%h main..HEAD`의 첫 커밋이 이 일의 착수 등재나 닫는 노드의 마크(이미 마크된 노드면 삭제, 상태 상세만 고치는 브랜치면 그 수정)인지, 노드를 닫거나 상태 상세만 고치는 브랜치면 바뀐 것이 작업 트리와 그 노드가 링크한 문서뿐인지도 본다. 어긋나면 머지로 가지 않고 브랜치를 main에서 다시 만들어 착수 등재부터 한다(`fix-main`이 옮긴 브랜치는 예외). 남은 지적은 고치거나, 하지 않기로 하고 근거와 틀렸을 때의 비용을 작업 트리나 커밋에 적거나, 다른 일이면 작업 트리에 등재한다. 뒤의 둘은 사용자에게 알린다.
2. 배운 것을 해당 문서에 반영한다. 빠뜨린 것이 있는지는 [ingest-workflow.md](../../../AGENTS/epistemic-rules/ingest-workflow.md) "기록하는 때"로 보고, 이 일로 끝난 계획 같은 날짜 문서는 [document-temporality.md](../../../AGENTS/epistemic-rules/document-temporality.md) "날짜 프리픽스의 의미와 종결 신호"의 순서로 닫는다. 의미 감사 위반과 되풀이된 형식 위반은 막지 못한 원인과 방지 장치를 짝으로 올리고, 바로 넣을 수 있는 장치는 넣는다. 되풀이하거나 빠뜨린 절차가 있으면 workflow-wrapping 스킬로 제안한다. 노드에만 적힌 결정 근거와 열린 노드가 기대는 내용은 해당 문서나 노드로 옮긴다(4단계가 노드를 지운다). `python3 AGENTS/epistemic-rules/tools/audit.py .`의 위반을 고치고 모두 커밋한다.
3. 큰 변경이거나 긴 세션을 끝낼 때면 semantic-audit 스킬로 의미 감사를 받고 발견을 처리한다. 이 작업이 의미 감사 자체일 때도 그 스킬의 "기록" 단계는 4단계 뒤에 한다. 기록 커밋이 브랜치의 끝에 있어야 `merge`가 감사 표시를 머지 커밋에 잇는다.
4. 작업 워크트리에서 `unit_task.py finish`를 실행한다. 완료 표시와 노드 삭제를 두 커밋으로 남긴다. 머지 뒤에야 확인할 수 있는 수정이면 노드의 상태 상세에 "확인 대기"를 적어 커밋한 뒤 `finish --pending`을 쓴다. 브랜치 속성을 적은 노드가 없는 브랜치(노드 여럿을 닫거나, 이미 마크된 노드를 지우거나, 상태 상세만 고친 것)는 `finish`를 쓰지 않고, 닫은 노드가 있으면 마크와 삭제를 손으로 나눠 커밋한다.
5. `git push`를 한다. `finish`는 푸시하지 않는다.
6. 방식을 정한다. 사용자가 PR 생략을 허락했을 때만("그냥 머지해", "PR 생략") 직접 머지이고, 그 밖에는 PR이다. 예약이나 cron이 연 세션은 늘 PR이다. 어느 쪽인지 모호하면 묻는다.
   - PR: 결정을 기다리지 않고 pr-create 스킬로 연다. PR의 Approve가 머지 결정을 겸한다.
   - 직접 머지: 브랜치, 바뀐 파일 수, 핵심 변경, 짚을 점을 보고하고 결정(머지, 추가 정정, 폐기)을 받는다. 정정하면 2단계의 감사를 다시 통과시켜 커밋, 푸시하고 다시 보고한다.
7. 직접 머지는 결정을 받은 뒤 주 워크트리로 옮겨 `unit_task.py merge <브랜치> --summary "<무엇을 왜 바꿨는가>"`를 실행한다. 푸시와 정리까지 한다. 승인이나 검토 여부는 메시지에 적지 않는다.
8. 이 레포(레포지토리)가 다른 레포의 서브모듈이면 상위 레포마다 올라가며 포인터를 이 레포의 main으로 올려 커밋하고 푸시한다. 포인터만 바꾸는 커밋은 상위 레포의 main에 바로 해도 되고, 상위 레포가 정한 절차가 있으면 그것을 따른다. 상위에서 `git submodule status`에 `+`가 없고 `git diff --submodule`이 비면 끝이다.

원격에서 머지했으면 주 워크트리에서 `git pull --no-rebase origin main` 뒤 `unit_task.py cleanup <브랜치>`로 정리한다. main에 직접 올라간 커밋은 `unit_task.py fix-main <type> <영문-설명>`으로 정정한다. 푸시하지 않은 것이면 옮겨진 브랜치의 작업 트리에 노드와 브랜치 속성을 적어 커밋한 뒤 1단계부터 밟고, 머지 요약에 "main 직접 커밋 정정"을 넣는다. 이미 푸시한 것이면 도구가 정정 머지를 준비하고 멈추므로 사용자 결정을 받고 안내한 명령을 친다.

막히거나 예외일 때: 머지 방식, 폐기, 직접 커밋 정정은 [merge-types.md](../../../AGENTS/epistemic-rules/unit-task-workflow/merge-types.md), 지적이 이 작업에 드는지는 [stopping-points.md](../../../AGENTS/epistemic-rules/unit-task-workflow/stopping-points.md) "작업 중 드러난 하위 이슈", 훅이 막으면 [git-hooks.md](../../../AGENTS/epistemic-rules/git-hooks.md) "막혔을 때".
