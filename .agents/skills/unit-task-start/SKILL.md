---
name: unit-task-start
description: 레포의 파일을 바꾸는 일에 착수할 때, 작업 브랜치나 워크트리를 만들 때, 끊긴 작업을 이어받을 때 사용한다. main에 반영할 변경은 한 줄 수정이라도 여기에 든다.
---

# 단위 작업의 시작과 진행

명령은 레포 루트에서 실행한다. 윈도우는 `python3` 대신 `python` 또는 `py`를 쓴다.

## 시작

1. `git grep -n "<핵심 어구>" -- worklog/TASK_TREE.md`로 이 일의 노드를 찾는다. 세션 시작 요약의 "main에 머지되지 않은 브랜치와 그 진행 노드"에 같은 일이 있으면 새로 시작하지 않는다. 노드 하나는 main 머지 한 번으로 끝낼 의미 단위로 잡고, 크면 나눈다.
2. 무엇을 확인하면 끝인지 정하고, 깔고 가는 가정을 밝힌다. 목표나 전제가 불확실하면 묻는다.
3. 브랜치, 워크트리, 착수 등재, 시작점 커밋을 한 번에 만든다. 없는 노드면 `--new`를, 다른 노드의 하위로 두려면 `--parent "<상위 노드 제목>"`도 붙인다. type은 변경 종류(feature, fix, docs, refactor, chore 등, 전체는 `start --help`)다.

   `python3 AGENTS/epistemic-rules/tools/unit_task.py start <type> <영문-소문자-설명> --node "<노드 제목>"`

   도구가 이 세션의 워크트리와 작업 브랜치를 이미 만들었으면 `start`를 쓰지 않는다. 그 자리에서 노드를 `[/]`로 바꾸고 하위에 `- 브랜치: <브랜치> (워크트리: <주 워크트리 기준 상대 경로>)`를 적어 첫 커밋으로 남기고 푸시한다.
4. 출력된 워크트리에서 작업한다. 주 워크트리의 브랜치는 바꾸지 않는다. git이 추적하지 않는 파일은 새 워크트리에 없으므로 필요하면 다시 만든다.
5. 이 일에 맞는 스킬을 부르고, `epistemic-structure/`에서 작업 범위의 문서를 찾아 기존 결정과 부딪히는지 본다. 다른 규범 문서를 미리 읽지 않는다.
6. 구조 변경이나 대량 정리처럼 되돌리기 번거로운 일이면 실행 계획보다 먼저 무엇을 해결하는지, 빠진 경우와 부작용이 있는지를 검토해 사용자에게 보이고, 단계마다 커밋 전에 다른 검토자의 검토를 받는다.

## 이어받기

그 브랜치의 워크트리로 간다. 없으면 `git worktree add <경로> <브랜치>`로 만들고 `git submodule update --init`을 실행한다. `git log main..HEAD`로 어디까지 했는지 보고, 노드 상태와 마지막 커밋이 어긋나면 바로잡는다. 열린 PR이 있으면 pr-respond 스킬로 잇는다.

## 진행

- 하위 노드는 앞에서부터 한다. 하나가 끝날 때마다 `[x]`로 바꾸고, 새로 드러난 일을 더하고, 커밋하고 푸시한다. 여러 건을 한 커밋에 묶지 않는다. 오래 걸릴 수 있는 검증은 커밋과 한 명령으로 묶지 않는다.
- 큰 단계를 넘기 전과 보고하기 전에, 레포 밖 임시 폴더에만 있는 판정과 원장을 작업 트리의 진행 노드로 옮겨 커밋한다. 원장 파일은 `.tmp/`에 둔다.
- 원격에 없는 커밋을 가리키는 서브모듈 포인터는 커밋하지 않는다.
- 마치면 unit-task-finish 스킬을 따른다.

막히거나 예외일 때: 단위의 크기는 [unit-task.md](../../../AGENTS/epistemic-rules/unit-task.md) "단위 작업", 이미 있는 노드를 닫기만 하거나 main에 반영하지 않는 작은 변경은 [procedure-shrinking.md](../../../AGENTS/epistemic-rules/unit-task-workflow/procedure-shrinking.md), 워크트리를 쓸 수 없는 레포는 [branch-strategy.md](../../../AGENTS/epistemic-rules/branch-strategy.md) "작업 공간", 막힌 main 커밋의 변경을 새 워크트리로 옮길 때는 [git-hooks.md](../../../AGENTS/epistemic-rules/git-hooks.md) "막혔을 때".
