---
date created: 2026-10-26
date modified: 2026-12-19
tags: [epistemic-structure, epistemic-rules]
---

# 범주 판별

`epistemic-structure/`는 다섯 범주로 나뉜다. 각 범주의 정의는 그 범주 묶음 요지의 "정의"가 SSOT(single source of truth; 단일 진실 공급원)다.

- [온톨로지 규범](../ontology/AGENTS/epistemic-rules.md) "정의": "우리 도메인에 무엇이 존재하는가"
- [지식 규범](../knowledge/AGENTS/epistemic-rules.md) "정의": "세상이 어떠한가"
- [지향 규범](../direction/AGENTS/epistemic-rules.md) "정의": "무엇을 추구하는가"
- [전략 규범](../strategy/AGENTS/epistemic-rules.md) "정의": "왜 이렇게 하기로 했는가"
- [명세 규범](../specification/AGENTS/epistemic-rules.md) "정의": "무엇이 어떻게 되어야 하는가"

작업 상태와 작업 트리를 담는 [worklog/](../../worklog/AGENTS.md)는 이 다섯 범주에 속하지 않으며, `epistemic-structure/` 밖의 별도 최상위 폴더다.

## 판별 규칙

- 같은 단어를 두 사람이 다른 뜻으로 쓸 수 있는가 -> `ontology/`
- 이 내용은 우리의 결정이나 희망이 아니라 조사, 관찰, 시험으로 확인한 사실인가 -> `knowledge/`
- 진단과 방안 없이 우리가 추구하는 목적이나 원칙만 밝히는가 -> `direction/`
- 상황을 진단하고 대안을 견주어 정한 것인가, 또는 이 내용을 바꾸면 "왜 그렇게 했나"에 대한 설명만 달라지는가 -> `strategy/`. 겉모습이 원칙이나 목표(첫 출시 범위, 대상 고객, 설계 원칙 등)여도 진단에서 나왔으면 전략이다. 목표를 정한 것만으로는 전략이 서지 않는다. 한 문서에 지향과 전략이 섞이면 나눈다. 단, 한 명세 안에서 닫히는 미시적 설계 결정은 진단을 거쳤어도 아래 `specification/`에 둔다
- 이 내용을 바꾸면 실제 산출물이나 운영 행동이 달라지는가 -> `specification/` (기획의 규칙, 화면의 상호작용, 코드 프로젝트면 코드, 빌드, 배포, 문서 워크스페이스면 도메인의 운영 절차와 파이프라인이 그 예다). 한 명세 안에서 닫히는 미시적 설계 결정(다른 문서가 기대지 않는 범위의 이름, 형식, 기본값, 세부 동작의 선택)은 그 근거, 기각한 대안과 함께 여기에 둔다. 아직 적용하지 않는 초안과 결정 전의 안은 `strategy/`에 둔다

## 교차 링크

한 주제가 여러 폴더에 걸칠 수 있다. 이때 중복을 피하려면:

- 개념 정의(용어 구분, 엔티티 관계)는 `ontology/`에만 둔다.
- 확인한 사실(조사, 관찰, 시험, 벤치마크, 환경 조건)은 `knowledge/`에만 둔다.
- 지향(목적, 원칙)은 `direction/`에만 둔다.
- 결정의 근거(이유, 배경)는 `strategy/`에 둔다. 한 명세 안에서 닫히는 미시적 설계 결정의 근거와 기각한 대안만 그 명세에 함께 둔다.
- 명세(요구사항과 예외, 규칙, 구조)는 `specification/`에만 둔다.
- 범주 사이의 링크는 [category-links.md](epistemic-rules/category-links.md)를 따른다. 근거 링크는 추상적 존재 순서에서 뒤의 것이 앞의 것을 가리키고, 용어 링크는 ontology를 가리키며, 출처 표기와 진단 대상 링크는 방향을 보지 않는다.
