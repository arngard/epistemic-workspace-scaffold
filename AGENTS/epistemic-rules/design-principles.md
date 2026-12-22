---
date created: 2026-10-26
date modified: 2026-12-23
tags: [규칙, epistemic-rules]
description: 규약, 구조, 코드의 설계 판단이 갈릴 때 마지막으로 견주는 세 기준(대칭성, 일관성, 예측 가능성)
---

# 설계 원칙

설계 판단이 갈릴 때의 최후 우선 기준(tiebreaker)이다. 모든 규약과 구조 결정에 걸린다. 코드와 데이터 모델에는 [코딩 지침](../../implementation/AGENTS/epistemic-rules/coding-guidelines.md) "강타입"을 더한다.

- 대칭성(symmetry): 같은 역할의 요소는 같은 형식을 갖는다. 레이어 사이, 플랫폼 사이도 같은 패턴이다.
- 일관성(consistency): 예외적 패턴을 최소화한다. 한 번 익힌 패턴이 어디서나 재사용된다.
- 예측 가능성(predictability): 새 요소를 추가할 때 그 위치와 형식이 기존 패턴에서 따라 나온다.
