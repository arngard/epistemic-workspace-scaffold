---
date created: 2026-10-26
date modified: 2027-01-02
tags: [규칙, 도구, epistemic-rules]
description: 상류 도구마다 언제 어떤 명령을 쓰는지의 목록과 형식 감사, 색인 생성, 시험의 운용 규칙
---

# 상류 도구

[tools/](tools/) 폴더는 에이전트 운영을 보조하는 실행 스크립트를 담는다. 문서가 아닌 도구 파일만 두며, 폴더 디스크립터 대신 이 문서가 안내를 맡는다. 인자, 판정, 종료 코드의 정본은 각 스크립트의 docstring이다.

명령은 워크스페이스 루트에서 `python3 -B AGENTS/epistemic-rules/tools/<도구>`로 돌리고, 윈도우에서는 `python3` 대신 `python`이나 `py -3`을 쓴다.

## 구성

| 언제 | 도구 | 관련 규범 |
|------|------|------|
| 세션을 시작할 때(훅이 돌린다) | [session_brief.py](tools/session_brief.py) `.` | [session-brief-extensions.md](session-brief-extensions.md) |
| 단위 작업의 시작, 마감, 머지, 정리, 남은 브랜치 조회, main 직접 커밋 정정 | [unit_task.py](tools/unit_task.py) `start`, `finish`, `merge`, `cleanup`, `leftovers`, `fix-main` | [unit-task-workflow.md](unit-task-workflow.md) |
| 형식 감사의 결과를 직접 볼 때 | [audit.py](tools/audit.py) `.` | 아래 "기계 감사 스크립트" |
| 의미 감사의 후보를 모으고 마감할 때 | [audit_candidates.py](tools/audit_candidates.py) `collect .`, `close .` | [epistemic-auditor.md](agent-roles/epistemic-auditor.md) |
| 의미 감사가 필요한지 볼 때(요약이 돌린다) | [check_semantic_audit.py](tools/check_semantic_audit.py) `.` | [epistemic-auditor.md](agent-roles/epistemic-auditor.md) "호출 시점" |
| 색인을 손으로 다시 만들 때 | [build_index.py](tools/build_index.py) `.` | [folder-index.md](folder-index.md) "생성과 확인" |
| 태그 목록을 보고, 사용자가 승인한 병합과 삭제를 할 때 | [tag_inventory.py](tools/tag_inventory.py) `.`, [retag.py](tools/retag.py) `.` | [tags.md](tags.md) "어휘 정리" |
| 클론의 환경을 점검하고 맞출 때 | [setup.py](tools/setup.py) `check .`, `plan .`, `apply . <id ...>` | [workspace-setup.md](workspace-setup.md) |
| git 동작마다(훅이 돌린다) | [git_checks.py](tools/git_checks.py) | [git-hooks.md](git-hooks.md) |
| 응답이 끝날 때(훅이 돌린다) | [agent_hook.py](tools/agent_hook.py) | [tool-environment.md](tool-environment.md) "응답 종료 훅" |
| 에이전트가 커밋하려 할 때(훅이 돌린다) | [agent_hook.py](tools/agent_hook.py) | [tool-environment.md](tool-environment.md) "커밋 전 확인 훅" |

자손은 상류 도구를 고치지 않고 확장 지점을 쓴다: [audit-extensions.md](audit-extensions.md)(감사), [session-brief-extensions.md](session-brief-extensions.md)(세션 시작 요약), [main-merge-checks.md](main-merge-checks.md)(main 머지), [git-hooks.md](git-hooks.md) "자손 설정"(git 훅).

## 시험

도구의 코드는 [코딩 지침](../../implementation/AGENTS/epistemic-rules/coding-guidelines.md)을 따른다. 고친 뒤 `python3 -m unittest discover -s AGENTS/epistemic-rules/tools/tests -v`로 [tests/](tools/tests/)의 시험을 돌린다.

## 기계 감사 스크립트

[audit.py](tools/audit.py)는 형식 정합성을 결정론적으로 검사하고 자손의 확장 검사도 실행한다. 점검 항목 목록의 SSOT(single source of truth; 단일 진실 공급원)는 그 docstring의 "점검 항목"이다. 의미 판단과 git 맥락은 [감사자](agent-roles/epistemic-auditor.md)의 몫이다.

- 세션 시작 요약과 main 머지의 훅이 돌린다. 훅을 거치지 않는 머지의 앞뒤([git-hooks.md](git-hooks.md) "훅이 막지 못하는 경우")와 결과를 직접 볼 때 말고는 답변마다 따로 돌리지 않는다.
- 위반과 실행 오류는 main 머지를 막고 경고는 통과한다. 경고는 판단이 필요한 신호라 기계로 막지 않는다. 방치하면 쌓이므로, 감사 때 훑어 고치거나 지금 상태가 맞다고 판단해 받아들인다.
- 임계값은 상류가 `tools/_audit_core.py` 상단의 상수로 운영하고, 상속한 레포(레포지토리)는 고치지 않는다. 다른 값이 필요하면 경고를 받아들이거나 상류에 변경을 제안한다.
- `.tmp/`는 에이전트의 임시 작업 공간이다. git이 무시하고 감사에서 빠진다.

## 색인 생성 스크립트

[build_index.py](tools/build_index.py)는 폴더 색인을 만든다. 커밋할 때는 훅이 돌린다. `--dry-run`은 바뀔 경로만 내고, `--bundle-manifest`는 색인 대신 상류 묶음과 출고한 스킬, 서브에이전트 정의의 출고 목록만 만든다. 출고 목록은 훅이 만들지 않으며, 상류 레포만 목록에 드는 파일을 바꾸거나 더한 커밋에서 다시 만든다 (see: [instance-specialization.md](instance-specialization.md) "특수화 방식").
