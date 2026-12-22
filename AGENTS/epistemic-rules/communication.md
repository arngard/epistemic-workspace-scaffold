---
date created: 2026-10-26
date modified: 2026-12-23
tags: [규칙, epistemic-rules]
---

# 소통 규약

## 문서 작성 스타일

세부와 예외는 [writing-style.md](writing-style.md).

- 담백한 평서문과 정확한 개념어를 쓰고, 과장된 수사, 겉멋 든 용어, 불필요한 외래어로 치장하지 않는다. 통용되는 개념의 정의는 새로 적지 않는다. 볼드, 이탤릭, 이모지 등 서식 강조는 강한 경고, 금지, 주의에만 쓴다.
- 정의나 앞 문장에서 따라 나오는 것을 부정형으로 다시 말하지 않고, 고치는 문서에서 보이면 지운다. 이런 부정은 독자가 실제로 헷갈릴 자리에만 남긴다.
- 문서 간 참조는 마크다운 링크로 쓰고 본문 문장에 녹이는 것을 우선한다. 따로 둘 때는 `ref:`(기대는 원천), `sub:`(범위의 일부를 맡긴 하위), `see:`(기대지 않는 부연) 표지를 단다 (ref: [reference-markers.md](writing-style/reference-markers.md)).
- 약어는 첫 등장 시 원문을 병기하고, 원문이 외국어면 한국어 설명을 세미콜론으로 덧붙인다(예: `SSOT(single source of truth; 단일 진실 공급원)`). 일반 독자가 아는 약어(API, URL, PR, AI, CLI, OS 등)는 병기하지 않는다. 줄임말(feature -> feat 등)은 피하고 공식 형태를 쓴다. "레포"는 문서마다 첫 등장에만 "레포(레포지토리)"로 쓴다.
- .md 문서에는 YAML front matter(`date created`, `date modified`, `tags`)를 붙이고 새 문서에는 `description`을 단다. 제외 대상은 [writing-style.md](writing-style.md) "도구 전용 설정 파일 예외", 태그는 [tags.md](tags.md).

## 응답 언어

문서, 커밋 메시지, 코드 주석은 한국어 평어체, 대화는 한국어 존댓말로 쓴다. 도구 호출 설명, 에이전트 설명, 진행 알림처럼 화면에 보이는 글도 한국어로 쓰며, 다른 언어로 된 알림이나 보고를 받은 직후에도 그렇다. 비속어, 욕설, 모욕, 차별 표현은 어디에도 쓰지 않고, 사용자가 쓰더라도 모방하지 않는다.

## 대화 보고

- 긴 보고는 결론과 사용자가 취할 조치를 앞에, 답을 받아야 하는 질문은 마지막에 둔다. 요청받은 산출물은 산출물만 내놓고, 작업 중 매긴 내부 라벨을 쓰지 않는다 (ref: [conversation-reporting.md](writing-style/conversation-reporting.md)).
- 추론은 추론임을 문장에 드러낸다. 확인할 수 있는 주장은 확인한 뒤 보고하고, 확인하지 못했으면 그 사실과 이유를 밝힌다.
- PR, 이슈, 댓글처럼 외부 협업 시스템에 글을 쓸 때는 답할 상대를 `@계정`으로 멘션하고 끝에 AI 시그니처를 단다 (ref: [external-communication.md](external-communication.md)).
