---
date created: 2026-05-09
date modified: 2026-12-26
tags: [agents, 워크스페이스, 운영, epistemic-rules]
description: 단위 작업을 진입, 진행, 종료로 수행하는 틀의 이유와 기준. 실행 단계는 unit-task-start와 unit-task-finish 스킬에 있다
---

# 단위 작업 운영 흐름

단위 작업 하나를 진입, 진행, 종료로 수행하는 틀의 이유와 기준이다. 실행 단계의 정본은 [unit-task-start](../../.claude/skills/unit-task-start/SKILL.md)와 [unit-task-finish](../../.claude/skills/unit-task-finish/SKILL.md) 스킬이고, 기계적인 단계는 [unit_task.py](tools/unit_task.py)가 한다. 단위 작업이 무엇인가와 워크플로 조립은 [unit-task.md](unit-task.md)에 있다.

자료 여러 건의 유입, 메타 결정이나 정책 변경, 큰 마이그레이션이나 구조 재편, 도메인 모듈 신설, 한 세션을 넘어갈 가능성이 큰 작업은 이 흐름을 그대로 밟는다. 그보다 작은 변경도 단위 작업이고, main 같은 공용 브랜치에 반영하면 작아도 이 흐름을 밟는다. 절차를 줄일 수 있는 경우는 [procedure-shrinking.md](unit-task-workflow/procedure-shrinking.md)가 정한다.

## 진입 흐름

- 노드를 통째로 한 단위 작업으로 잡을지 자식들을 별도 단위 작업으로 쪼갤지의 결정이 곧 브랜치를 소유할 노드를 정한다 (ref: [unit-task.md](unit-task.md) "프로젝션 - 표현과 절차의 평탄화").
- 착수 등재(진행 중 표시와 브랜치 속성)를 담은 커밋이 브랜치의 첫 커밋이다. 다음 세션이 맥락을 복원하는 입구이고, 감사가 머지를 단위 작업과 짝짓는 시작점이다. 브랜치 속성의 워크트리 경로는 머신이 바뀌어도 쓰이도록 주 워크트리 기준 상대 경로로 적는다.
- 규범은 그 일의 스킬이 가리키는 절만 읽는다. 스킬과 규범의 문장을 기억에 기대 단언하지 않고, 그 단계에 이르면 스킬의 해당 단계를 다시 본다.

## 진행 흐름

- 중위 노드는 자식 단위 작업을 앞에서부터 수행하고 자식 사이에 트리를 갱신한다 (ref: [unit-task.md](unit-task.md) "워크플로"). 구체 작업이 특정 유형이면 그 스킬이 조립된다.
- 커밋은 처리 단위(자료 1건, 하위 단계 1개)마다 나눈다. 진행 지점이 이력에 남아야 끊겼을 때 회복 비용이 작다.
- 진행 기록은 다음 세션이 이어받을 수 있는 형태로 작업 트리에 둔다. 계획을 따로 문서로 둔 작업이면 그 문서에 둔다. 세션 임시 공간은 세션이 끝나거나 머신이 재시작하면 사라질 수 있고, 컨텍스트 압축은 예고 없이 올 수 있다.
- 원격에 없는 커밋을 가리키는 서브모듈 포인터는 다른 클론이 체크아웃하지 못한다.
- 멈추는 자리와 드러난 하위 이슈의 처분은 [stopping-points.md](unit-task-workflow/stopping-points.md).

## 종료 흐름

브랜치를 소유한 노드의 종료에서 밟는다. 그 아래 자식의 종료는 트리 마크와 커밋까지다.

- 워크로그는 머지된 뒤의 상태를 브랜치 안에서 미리 기록한다. 그러면 머지 직후 그대로 맞아 별도 정정 커밋이 생기지 않는다.
- 확인이 머지 뒤에만 가능한 수정(세션 시작 때 적재되는 지침, main에서만 도는 검사 등)의 노드는 `[/]`와 "확인 대기"로 남긴 채 머지하고, 그 환경에서 확인한 뒤 다음 단위 작업에서 완료로 표시한다 (ref: [working-principles.md](working-principles.md) "4. 목표 주도 실행").
- 노드는 완료 마크가 커밋에 남은 뒤에만 지운다. 무엇을 지우는지는 [task-tree.md](../../worklog/AGENTS/epistemic-rules/task-tree.md)의 삭제 규칙이 정한다.
- 결정 신호는 명시적이어야 한다. 대화의 승인("머지해")과 PR Approve가 같은 효력을 갖는다. 변경이 작아도 main 머지의 결정은 면제하지 않는다.
- 한 브랜치에 서로 다른 의미 단위를 묶었으면 착수 노드의 설명에 묶은 이유가 있어야 하고, 첫 커밋은 착수 등재나 닫는 노드의 마크(이미 마크된 노드면 삭제), 상태 상세만 고치는 브랜치면 그 수정이어야 한다. 어긋나면 머지하지 않는다. 직접 커밋을 옮긴 브랜치는 예외다 (ref: [merge-types.md](unit-task-workflow/merge-types.md) "main에 직접 올라간 커밋의 정정"). 노드를 닫거나 상태 상세만 고치는 브랜치는 바뀐 것이 작업 트리와 그 노드가 링크한 문서에만 걸려야 하고, 날짜 문서를 지우거나 닫는 일이 딸리면 착수 등재부터 한다 (ref: [procedure-shrinking.md](unit-task-workflow/procedure-shrinking.md)).
- 머지 방식은 [merge-types.md](unit-task-workflow/merge-types.md)가 정한다.
- 이 레포(레포지토리)가 다른 레포의 서브모듈이면 상위 레포의 포인터까지 맞추는 것이 한 단위다. 빠뜨리면 머지가 끝나도 상위가 옛 커밋을 가리킨다. 상위가 다시 더 상위의 서브모듈이면 올라가며 되풀이한다.

## 하위 문서

- [procedure-shrinking.md](unit-task-workflow/procedure-shrinking.md): 축약의 조건, 노드를 닫기만 하는 변경의 시작점. 작은 변경의 절차를 줄일지 정할 때 읽는다.
- [merge-types.md](unit-task-workflow/merge-types.md): PR과 직접 머지의 선택, 폐기, main에 직접 올라간 커밋의 정정. 머지 방식이 모호하거나 예외일 때 읽는다.
- [stopping-points.md](unit-task-workflow/stopping-points.md): 멈추는 자리와 드러난 하위 이슈의 판별. 멈출지, 지적이 이 작업에 드는지 갈릴 때 읽는다.
