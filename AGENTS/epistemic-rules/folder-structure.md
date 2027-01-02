---
date created: 2026-07-05
date modified: 2027-01-02
tags: [agents, 규칙, 구조, epistemic-rules]
description: 폴더를 나누는 기준, 디스크립터와 부모 문서와 규범 폴더의 역할, 예외 폴더, 이동할 때 함께 고칠 것
---

# 폴더 구조 규약

## 폴더 구조와 디스크립터

중앙 색인 한 곳에 표를 쌓으면 색인이 비대해지므로, 하위 폴더로 나누고 색인도 폴더 단위로 나눈다.

- 폴더 분화: 직속 항목이 많아지면 하위 폴더로 분류한다. 임계값은 감사가 경고한다. 의미 단위 분류가 기본이고, 동등한 값의 대량 나열(도서 목록 성격)이면 순차 분류(알파벳, 날짜)를 쓴다. 어느 축으로 나눠도 한 문서가 여러 갈래에 걸려 찾기가 오히려 나빠지는 폴더(서로 링크로 엮인 노드의 카탈로그 등)는 나누지 않기로 정하고 [folder-index.md](folder-index.md) "색인을 두는 폴더"의 `flat` 사유를 적는다. 이 면제는 그 폴더의 직속 문서에만 걸리고 하위 폴더로 이어지지 않는다.
- 폴더 디스크립터: 폴더는 `AGENTS.md`를 가진다(예외는 아래 항목들). 폴더의 정체성과 규범을 맡고, 항목 나열은 생성 색인 `INDEX.md`가 맡는다. 루트 `AGENTS.md`는 전역 진입점, 폴더 `AGENTS.md`는 그 서브트리의 안내이며, 규칙이 충돌하면 하위가 자기 서브트리에 우선한다. 상류 묶음이 있는 폴더의 `AGENTS.md`는 본문 첫 줄에서 그 요지를 가져온다(`@AGENTS/epistemic-rules.md`). `AGENTS.md`가 있는 폴더마다 내용이 `@AGENTS.md` 한 줄인 `CLAUDE.md`를 둔다. 그 폴더의 파일을 다룰 때 `AGENTS.md`를 읽게 하는 장치다(ref: [entry-files.md](tool-environment/entry-files.md)). 폴더를 신설하면 두 파일을 같은 커밋에 둔다.
- 부모 문서: 폴더 `X/`와 같은 이름의 문서 `X.md`는 그 폴더가 이 워크스페이스에서 담는 것을 소개하고, 주요 문서를 본문 글 속에서 링크할 수 있다. 쌍을 두는 규칙은 [workspace-and-project-structure.md](workspace-and-project-structure.md) "하위 문서 폴더 규칙"에 있다.
- 규범 폴더: 각 폴더의 `AGENTS/`가 그 폴더 작업의 규범을 담는다. 상류 규범은 고정 이름 묶음(요지 `epistemic-rules.md`와 `epistemic-rules/`)에, 자손 규범은 그 옆의 낱개 문서에 둔다. 규범 폴더와 그 아래에는 `AGENTS.md`와 `CLAUDE.md`를 두지 않는다(`AGENTS/AGENTS/` 반복 방지). 늘 필요한 규범은 가져오기(`@` 줄)로, 상황에 따른 규범은 링크로 둔다. 요지는 늘 읽히므로 짧게 쓴다. 가져오기는 폴더 `AGENTS.md`와 묶음 요지에만 두고 세부 문서에는 두지 않는다. 펼침은 네 단계까지이며, 가장 깊은 사슬은 `CLAUDE.md` -> `AGENTS.md` -> 요지 -> 세부의 세 단계다.
- 존재의 SSOT(single source of truth; 단일 진실 공급원): 어떤 문서가 존재하는가는 파일시스템이 정하고 색인은 거기서 생성된다. 처리 대기처럼 행동을 유발하는 항목은 디스크립터가 아니라 `INDEX.yaml`과 작업 트리에 둔다.
- 순차 분류: 날짜, 시각, 알파벳 나열처럼 구조가 자명한 분류는 분류 최상위가 `INDEX.yaml`로 선언하고 구성을 한꺼번에 설명한다(sub: [folder-index.md](folder-index.md) "색인을 두는 폴더"). 그 아래 폴더에는 부모 문서와 `AGENTS.md`, `CLAUDE.md`를 두지 않는다. 이 선언 없이 폴더마다 항목을 나열하려고 연, 연월, 연월일 이름(`yyyy`, `yyyy-MM`, `yyyy-MM-dd`)으로 나눈 폴더는 순차 분류가 아니므로 디스크립터와 색인을 두되, 이름이 구성을 설명하므로 부모 문서는 두지 않아도 된다.
- `implementation/`과 `evidence/reference/` 예외: 구현 프로젝트 내부와 자료 폴더 내부에는 폴더 분화와 디스크립터 의무를 적용하지 않는다. 소스 트리는 코드 생태계의 관례가 지배하고, 자료 폴더는 자료의 내용이 담기는 자리다. 본 규약은 두 폴더의 바로 아래 층(직할 `AGENTS.md`, `CLAUDE.md`, 규범 폴더 `AGENTS/`)까지만 걸린다.
- 실체 0건 폴더: 폴더를 신설하면 첫 실체 문서 1건을 같은 단위 작업에 포함한다. 스캐폴드가 출고하는 표준 폴더(다섯 범주, `ontology/`의 네 구성 요소 폴더, `worklog/`, `evidence/`와 그 아래 두 폴더, `implementation/`)는 실체가 0건이어도 첫 실체를 기다리는 정상 상태다. `CLAUDE.md`와 규범 폴더는 실체로 세지 않는다.

## 폴더, 파일 이동 시 연쇄 갱신

이동이나 리네임은 참조하는 문서의 링크, 디스크립터 안내, `INDEX.yaml` 항목, 규범이면 그 트리거와 부모 문서의 링크까지 같은 커밋에서 고쳐야 끝난다. 반쪽만 고친 상태로 남으면 이후 수습 비용이 예방 비용보다 크다. 실행 단계는 [document-authoring 스킬](../../.claude/skills/document-authoring/SKILL.md)의 폴더와 이동 단계에 있다.

- 찾는 범위는 레포(레포지토리) 전체다. `.claude/`, `implementation/`, 코드 주석도 규범과 문서를 인용한다.
- 다섯 범주(`ontology/`, `knowledge/`, `direction/`, `strategy/`, `specification/`)에 함께 걸리는 일괄 작업은 일부 범주만 반영하고 끝나지 않았는지 교차 확인한다.
- 개편 규모가 크면 단위 작업을 끝내기 전에 의미 감사를 받는다(see: [semantic-audit 스킬](../../.claude/skills/semantic-audit/SKILL.md)). 위 확인은 예방이고 감사는 사후 점검이라 둘 다 한다.
