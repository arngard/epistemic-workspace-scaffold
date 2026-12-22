---
date created: 2026-10-26
date modified: 2026-12-23
tags: [worklog, epistemic-rules]
---

# 워크로그 규범

단위 작업의 진입과 종료에서 갱신되는 운영 메타 영역이다 (ref: [unit-task-workflow.md](../../AGENTS/epistemic-rules/unit-task-workflow.md)). 완료 이력의 SSOT(single source of truth; 단일 진실 공급원)는 git 이력이며, 이 폴더에 별도 이력 파일을 두지 않는다.

- [TASK_TREE.md](../TASK_TREE.md): 작업 계층 트리(현재 상태와 다음 작업 포인터). 착수 등재, 완료 표시, 노드 삭제는 unit-task-start와 unit-task-finish 스킬이 `unit_task.py`로 한다. 손으로 고칠 때는 아래 표기를 지킨다.
- [STATUS.md](../STATUS.md): 감사와 주기 작업의 마지막 수행 시각. 의미 감사 행은 semantic-audit 스킬이 고친다. 다른 행은 결과를 보고 처리한 뒤 KST 시각(`yyyy-MM-dd HH:mm:ss`)으로 덮어쓴다. 행을 더하거나 주기를 바꿀 때 [status-registry.md](epistemic-rules/status-registry.md)를 읽는다.

@epistemic-rules/task-tree.md
