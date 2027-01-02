---
date created: 2026-10-26
date modified: 2027-01-02
tags: [epistemic-structure, epistemic-rules]
description: 다섯 범주를 가르는 판별 규칙과, 한 주제가 여러 범주에 걸칠 때 내용을 나누고 잇는 규칙
---

# 범주 판별

`epistemic-structure/`는 [ontology](../ontology/AGENTS/epistemic-rules.md), [knowledge](../knowledge/AGENTS/epistemic-rules.md), [direction](../direction/AGENTS/epistemic-rules.md), [strategy](../strategy/AGENTS/epistemic-rules.md), [specification](../specification/AGENTS/epistemic-rules.md) 다섯 범주로 나뉜다. 각 범주의 정의와 작성 스타일은 그 범주의 규범에 있다. 지식과 결정이 기대는 증거(받은 자료와 우리의 시험, 관찰 기록)는 [evidence/](../../evidence/AGENTS/epistemic-rules.md)에 둔다. 작업 상태와 작업 트리를 담는 [worklog/](../../worklog/AGENTS.md)는 다섯 범주에 속하지 않는다.

## 판별 규칙

범주는 내용으로 정한다. 결정 주체(사용자, AI의 결정이나 권고)와 확정 여부는 범주를 가르지 않는다.

- 이 워크스페이스에서 뜻이 정해지거나 다른 곳과 뜻이 달라 헷갈릴 수 있는 개념이 무엇이고 어디까지인지(개체, 관계, 상위 유형, 기능이나 현상)를 밝히는가 -> `ontology/`. 온톨로지는 다른 범주와 배타적으로 나뉘지 않는다. 한 개념을 다른 범주나 구현에서 다루어도 그 개념이 무엇이고 어디까지인지는 온톨로지에 둔다. 일상어나 업계에서 통하는 뜻 그대로 쓰는 말은 정의하지 않는다
- 이 내용은 우리의 결정이나 희망이 아니라 조사, 관찰, 시험으로 확인한 사실인가 -> `knowledge/`. 시험이나 관찰 자체의 기록은 `evidence/experiments/`에 둔다
- 진단과 방안 없이 우리가 추구하는 목적이나 원칙만 밝히는가 -> `direction/`
- 상황을 진단하고 대안을 견주어 정한 것인가, 또는 이 내용을 바꾸면 "왜 그렇게 했나"에 대한 설명만 달라지는가 -> `strategy/`. 겉모습이 원칙이나 목표(첫 출시 범위, 대상 고객, 설계 원칙 등)여도 진단에서 나왔으면 전략이다. 목표를 정한 것만으로는 전략이 서지 않는다. 한 문서에 지향과 전략이 섞이면 나눈다. 대안을 견주는 중인 안도 여기에 둔다
- 이 내용을 바꾸면 실제 산출물이나 운영 행동이 달라지는가 -> `specification/` (기획의 규칙, 화면의 상호작용, 코드 프로젝트면 코드, 빌드, 배포, 문서 워크스페이스면 도메인의 운영 절차와 파이프라인이 그 예다). 아직 적용하지 않는 초안도 내용이 명세면 여기에 두고 `status: 초안`으로 표기한다. 한 명세 안에서 닫히는 미시적 설계 결정은 진단을 거쳤어도 근거, 기각한 대안과 함께 그 명세에 둔다. 명세보다 앞 자리의 문서가 기대지 않는 범위의 이름, 형식, 기본값, 세부 동작의 선택이 그런 결정이며, 다른 명세와 구현이 따르는 것은 무방하다

## 교차 링크

한 주제가 여러 범주에 걸치면 내용마다 위 규칙으로 정한 한 범주에만 두고 나머지는 링크한다.

- 다른 범주는 온톨로지의 표제어를 쓰고 다시 정의하지 않는다. 용어 링크는 첫 등장에 걸고, 그 뒤에도 다른 뜻으로 읽힐 수 있는 자리에는 다시 건다. 상위 문서(`X.md`)가 이미 링크한 표제어는 그 하위 문서(`X/Y.md`)의 첫 등장에서 생략할 수 있다.
- 근거 링크(용어 링크나 출처 표기가 아닌 `ref:`와 `sub:`, 근거를 밝히는 본문 링크)는 증거, `knowledge/`, `direction/`, `strategy/`, `ontology/`, `specification/`, 구현 순서에서 뒤의 것이 앞의 것을 가리킨다. 앞의 것이 뒤의 것을 안내할 때는 세부 링크를 쓰고 따로 두면 `see:`를 단다.
- 링크의 종류나 방향이 모호하면 [category-links.md](epistemic-rules/category-links.md)를 읽는다.
