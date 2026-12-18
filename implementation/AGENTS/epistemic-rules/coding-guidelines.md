---
date created: 2026-07-02
date modified: 2026-12-19
tags: [agents, 코딩, epistemic-rules]
---

# 코딩 지침

> 코드를 다루는 단위 작업에 적용되는 지침. 일반 작업 태도는 [working-principles.md](../../../AGENTS/epistemic-rules/working-principles.md)를 따르고, 본 문서는 코드 특유의 항목만 다룬다. 문서 전용 작업에는 적용되지 않는다.

## 성공 기준을 테스트로

[working-principles.md](../../../AGENTS/epistemic-rules/working-principles.md) 목표 주도 원칙의 코드 형태. 행동 수준의 성공 기준은 테스트로 고정한다.

- "검증을 넣어라" -> 잘못된 입력에 대한 테스트를 먼저 쓰고 통과시킨다.
- "버그를 고쳐라" -> 버그를 재현하는 테스트를 먼저 쓰고 통과시킨다.
- "리팩터링하라" -> 전후로 테스트가 통과하는지 보장한다.

단, 테스트는 타입이 닿지 못하는 행동, 회귀, 경계 조건을 고정하는 보완적 검증이다. [design-principles.md](../../../AGENTS/epistemic-rules/design-principles.md) 설계 원칙의 강타입(correctness by construction)에 따라, 타입이 잡아야 할 오류를 테스트에 위임하지 않는다.

## 구조 재편

모듈 구성을 바꾸는 재편처럼 되돌리기 번거로운 구조 변경은 새 구조를 원본 곁의 다른 폴더에 만들어 옮긴다. 같은 입력으로 원본과 작게 대조하며 단계적으로 옮기고, 마지막에 진입점을 바꾼 뒤 원본을 지운다.

- 전환 전에 원본으로 기준 산출을 만들어 두고, 전환 뒤와 원본 삭제 뒤에 그것과 비교한다. 작업 동안 입력 자료를 갱신하지 않는다.
- 원본과 비교하는 대조 테스트는 옮긴 뒤 지우고, 원본 없이 성립하는 테스트(정의와 가속 구현의 일치 등)는 남긴다.

## 별도 작업으로 뺀 수정의 메모

의미상 다른 일이라 별도 작업으로 등재한 코드 수정은 작업 트리 등재와 함께 그 코드 곁(주석, 모듈 설명)에도 고칠 자리를 적어, 고칠 사람이 코드를 볼 때 바로 보이게 한다. 처분 기준은 [stopping-points.md](../../../AGENTS/epistemic-rules/unit-task-workflow/stopping-points.md) "작업 중 드러난 하위 이슈"다. 메모를 넣으면 부작용이 생기는 파일(주석까지 해시나 지문의 입력이 되는 파일 등)이면 가장 가까운 무해한 자리에 둔다.

## 규칙을 구현한 지점은 명세를 가리킨다

명세가 정한 규칙을 구현한 지점에는 코드 주석으로 그 명세를 가리킨다. 모든 함수가 아니라 규칙을 구현한 지점에만 둔다. 명세는 구현을 가리키지 않으며, 명세에서 구현을 찾을 때는 이 주석을 역으로 검색한다 (ref: [category-links.md](../../../epistemic-structure/AGENTS/epistemic-rules/category-links.md) "구현과 명세").

- 주석의 경로는 평문으로 적는다 (ref: [reference-markers.md](../../../AGENTS/epistemic-rules/writing-style/reference-markers.md) "표지 뒤에는 대상을 적는다").
- 구현이 서브모듈처럼 명세와 다른 레포(레포지토리)에 있으면 명세를 둔 레포를 찾을 수 있는 이름(호스트의 소유자와 레포 이름)부터 시작하는 경로와 절 이름을 적는다. 예: `<소유자>/<레포>/epistemic-structure/specification/<문서>.md "<절 이름>"`.

## 주석과 스크립트 머리의 이력

코드 주석과 스크립트 머리(모듈 설명, docstring)도 문서처럼 현재 동작과 그 이유를 쓴다 (ref: [document-temporality.md](../../../AGENTS/epistemic-rules/document-temporality.md) "시간성 혼합 금지"). 이름, 값, 동작이 바뀐 사실을 보존하려고만 남기는 이력(옛 이름, 바뀌기 전 값)은 적지 않고 커밋에 맡긴다. 특이한 선택이 이유를 모른 채 원복될 위험이 예상될 때만 그 근거 요지를 남기고 경위는 쓰지 않는다(그 절의 근거 보존 예외).

## 메시지

에러 메시지는 첫 문장을 영어로, 상세를 한국어로 쓴다.
