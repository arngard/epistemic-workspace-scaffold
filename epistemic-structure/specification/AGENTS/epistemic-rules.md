---
date created: 2026-10-26
date modified: 2027-01-02
tags: [specification, epistemic-rules]
---

# 명세 규범

## 정의

요구사항과 그 예외의 명세로, 무엇이 어떻게 되어 있어야 하는지의 도면이다. 기획의 규칙, 디자인의 상호작용, 기술의 구조와 동작을 담는다. 모듈 정의, 의존성 규칙, 빌드와 배포, 도메인의 운영 절차도 여기에 든다. 질문 형태는 "무엇이 어떻게 되어야 하는가"다. 내용이 명세면 아직 적용하지 않는 초안도 이 폴더에 두고 front matter에 `status: 초안`을 단다. 이 필드가 없는 명세는 지금 적용 중이고, 초안을 적용하면 필드를 지운다. 대안을 견주는 중이라 무엇을 명세로 할지 정하지 않은 안은 내용이 전략이라 [strategy/](../../strategy/AGENTS.md)에 둔다. 이 인스턴스의 환경에 결부된 명세도 이 폴더에 둔다. 인스턴스 고유의 워크스페이스 운영 규범은 이 폴더가 아니라 해당 `AGENTS/`의 묶음 옆 낱개 문서에 둔다 (ref: [AGENTS/epistemic-rules/instance-specialization.md](../../../AGENTS/epistemic-rules/instance-specialization.md) "특수화 방식"). 시험을 어떻게 할지 정한 실험 설계도 여기에 둔다. 명세는 근거로 ontology, knowledge, direction, strategy 문서를 가리킨다.

## 명세 읽기

이 폴더의 명세는 구현 때 함께 참조되어 서로를 지지하므로, 존재를 모르면 위반 구현이 나온다. 설계 결정과 구현 착수 전에, 그리고 모듈 구성, 의존성, 도메인의 운영 절차를 바꾸기 전에 이 폴더의 [INDEX.md](../INDEX.md)로 명세 전체를 확인하고 걸리는 명세를 모두 읽는다.

## 작성 스타일

- 구현을 보고하는 해석, 분석문이 아니라 설계자 시각의 명세로, 선언문으로 쓴다. 구현에서 의미를 역추출했더라도 결과물은 명세로 기술하고, "코드에서 확인한" 같은 분석 메타 서술은 쓰지 않는다.
- 절 제목은 명사 라벨보다 그 설계가 무엇을 이루는지의 선언으로 쓴다. 예: "작업 처리기 추가"가 아니라 "작업 처리기는 수평 확장 가능하다".
- 항목이 여럿인 나열, 대조, 매핑은 줄글에 넣지 않고 목록이나 표로 쓴다. 줄글은 취지와 구조의 설명에 쓴다.
- 각 설계 요소의 즉각적 취지(무엇을 위해 이렇게 두는가)는 명세에 함께 적는다. 한 명세 안에서 닫히는 미시적 설계 결정([범주 판별](../../AGENTS/epistemic-rules.md) "판별 규칙")은 고른 이유와 기각한 대안, 정한 주체까지 명세에 함께 둔다 (ref: [attribution-scope.md](../../../AGENTS/epistemic-rules/writing-style/attribution-scope.md)의 결정의 표기 항목). 앞 자리의 문서(ontology, knowledge, direction, strategy)가 그 결정에 기대게 되면 결정과 그 근거를 `strategy/`로 옮기고 명세에서 [근거 링크](../../AGENTS/epistemic-rules/category-links.md)로 가리킨다.
- 명세는 구현을 가리키지 않는다. 구현이 규칙을 구현한 지점에서 주석으로 명세를 가리키고, 명세에서 구현은 그 주석을 역으로 검색해 찾는다 (see: [코딩 지침](../../../implementation/AGENTS/epistemic-rules/coding-guidelines.md) "규칙을 구현한 지점은 명세를 가리킨다").
- 코드로 표현 가능한 인터페이스, 타입, 에러 계약은 코드 자체가 명세다. 이 폴더에는 그 외의 상위 구조 결정만 남긴다.
