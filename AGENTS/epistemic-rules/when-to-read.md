---
date created: 2026-11-03
date modified: 2026-12-27
tags: [규칙, epistemic-rules]
description: 상황에 맞는 스킬 파일과, 스킬이 없는 일의 문서를 찾는 목록. 스킬 목록을 자동으로 받지 못하는 도구나 맞는 스킬이 없을 때 연다
---

# 이럴 때 읽는 문서

상황에 맞는 줄의 파일 하나를 연다. 스킬 목록을 자동으로 받는 도구는 "스킬" 절을 읽지 않고, 맞는 스킬이 없는 일일 때만 "스킬이 없는 일" 절을 본다.

## 스킬

- 파일을 바꾸는 일의 착수, 브랜치와 워크트리 만들기, 끊긴 작업 이어받기 -> [unit-task-start](../../.claude/skills/unit-task-start/SKILL.md)
- 작업의 마감, 머지 결정과 main 머지, 브랜치 정리, main에 직접 올라간 커밋 발견 -> [unit-task-finish](../../.claude/skills/unit-task-finish/SKILL.md)
- PR 만들기 -> [pr-create](../../.claude/skills/pr-create/SKILL.md)
- 열린 PR의 리뷰, 체크 실패, 충돌, 머지 -> [pr-respond](../../.claude/skills/pr-respond/SKILL.md)
- 새 사실, 의견, 예측, 결정, 자료의 유입 -> [ingest](../../.claude/skills/ingest/SKILL.md)
- 문서 쓰기, 고치기, 옮기기, 폐기 -> [document-authoring](../../.claude/skills/document-authoring/SKILL.md)
- 규범, 절차, 스킬, 역할 정의의 변경, 상속 규범의 특수화 -> [norm-authoring](../../.claude/skills/norm-authoring/SKILL.md)
- 상류 변경의 흡수 -> [upstream-absorb](../../.claude/skills/upstream-absorb/SKILL.md)
- 의미 감사 트리거 충족, 큰 변경 뒤의 감사 -> [semantic-audit](../../.claude/skills/semantic-audit/SKILL.md)
- 서브에이전트에 일을 맡기고 결과 받기 -> [delegate](../../.claude/skills/delegate/SKILL.md)
- 사용자가 자리를 비운 동안 오래 이어질 자율 작업 -> [long-run](../../.claude/skills/long-run/SKILL.md)
- 되풀이되거나 빠뜨린 절차를 감싸기 -> [workflow-wrapping](../../.claude/skills/workflow-wrapping/SKILL.md)
- 환경 갱신 알림, 설치, 점검 -> [workspace-setup](../../.claude/skills/workspace-setup/SKILL.md)

## 스킬이 없는 일

- 폴더 배치, 구현 프로젝트 등록 -> [워크스페이스 구조](workspace-and-project-structure.md)
- 공용 태그 쓰기 -> [공용 태그 형식](agent-tag-format.md)
- 이슈나 댓글처럼 PR 밖의 외부 글 -> [외부 소통 규약](external-communication.md)
- 상류 도구의 실행과 선택 -> [도구 안내](tools.md)
- 막힌 커밋, 머지, 푸시와 훅 설정 -> [git 훅](git-hooks.md)
- main 머지 검사 만들기 -> [main 머지 검사](main-merge-checks.md)
- 감사 확장 만들기 -> [감사 확장](audit-extensions.md)
- 세션 시작 요약의 확장 만들기 -> [세션 시작 요약과 확장](session-brief-extensions.md)
- 인스턴스 전용 감사자 만들기 -> [서브에이전트 역할](agent-roles.md)
- 설계 판단이 갈릴 때 -> [설계 원칙](design-principles.md)
- 원본 삭제나 대폭 재편을 판단할 때 -> [원본 보호 원칙](original-protection-principle.md)
- 단위 작업의 크기나 조립이 모호할 때 -> [단위 작업 개념](unit-task.md)
- 여러 단계나 에이전트로 나뉜 절차의 설계 -> [단계 권한 기준](unit-task/stage-authority.md)
- 새 용어 도입, 도메인 클래스 설계 -> [온톨로지 규범](../../epistemic-structure/ontology/AGENTS/epistemic-rules.md) "용어 도입 전 검증"
- 새 클래스나 모듈, 의존성, 도메인 운영 절차의 변경 -> [specification/](../../epistemic-structure/specification/INDEX.md), 구현 착수 -> [핵심 제약](../../epistemic-structure/specification/core-constraints.md)
- 조사, 문의, 신청처럼 파일을 바꾸지 않은 일을 마쳤을 때 무엇을 어디에 적을지 -> [기록하는 때](ingest-workflow.md)
- 도구 환경 확인, 교정이나 교훈을 기록할 자리 -> [도구 환경](tool-environment.md)
- 확인한 사실, 지향, 결정 근거 확인 -> [knowledge/](../../epistemic-structure/knowledge/INDEX.md), [direction/](../../epistemic-structure/direction/INDEX.md), [strategy/](../../epistemic-structure/strategy/INDEX.md)
- 범주를 건너는 링크 걸기 -> [category-links.md](../../epistemic-structure/AGENTS/epistemic-rules/category-links.md)
- 스캐폴드 구조의 이유 -> [5범주의 이유](why-epistemic-workspace.md), [진입점 근거](why-agents-md-not-conventions-md.md), [scaffolding 근거](why-scaffolding-not-single-file.md)
