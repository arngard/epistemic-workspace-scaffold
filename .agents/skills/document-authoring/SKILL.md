---
name: document-authoring
description: 워크스페이스 문서를 새로 쓰거나, 내용을 고치거나, 옮기거나 이름을 바꾸거나, 폐기할 때 사용한다.
---

# 문서 작성

새 사실, 의견, 예측, 결정, 자료가 계기면 `ingest` 스킬부터, 규범이나 절차를 쓰는 일이면 `norm-authoring` 스킬을 함께 따른다. 기존 문서의 내용만 고치면 4단계부터 한다.

1. 찾기: 폴더의 `INDEX.md`와 본문 검색으로 같은 주제의 문서를 찾는다. 있으면 그 문서를 고치고 없으면 새로 쓴다. 한 문서는 한 관심사만 다루고, 한 사실은 한 문서에만 두고 다른 문서는 링크한다.
2. 범주: 내용으로 정한다. 개념의 뜻과 경계는 `ontology/`, 확인한 사실은 `knowledge/`, 추구하는 목적과 원칙은 `direction/`, 진단해 정한 방안과 그 이유는 `strategy/`, 바꾸면 산출물이나 운영 행동이 달라지는 것은 `specification/`이다. 직접 시험하거나 관찰해 얻은 결과의 기록은 `evidence/experiments/`의 날짜 문서다. 문서의 절과 필드는 그 폴더의 규범(`AGENTS.md`가 가져온다)을 따른다.
3. 단위: 항목이 계속 늘고 항목마다 따로 읽히면 같은 이름 폴더의 하위 문서로 나눈다(`X.md`와 `X/Y.md`). 한 문단으로 녹는 근거는 나누지 않는다.
4. 시간성: 현재 상태를 담는 문서는 파일명에 날짜를 달지 않고 본문에 시간순 기록을 쌓지 않는다. 시점의 기록은 `yyyy-MM-dd <제목>.md`로 둔다. 날짜 문서를 고치기 전에 `date closed`, 없으면 폴더 `AGENTS.md`의 기본 수명으로 종결 여부를 본다. 종결됐으면 허용된 편집(아래 document-temporality.md 줄에서 본다) 밖에는 고치지 않는다. 이어지는 기록은 새 날짜의 문서로, 지금도 유효한 규칙이나 결정의 수정은 현재적 문서로 쓴다. 일이 끝난 날짜 문서는 유효한 규칙과 결정을 먼저 현재적 문서로 옮긴다. 그 뒤 계획처럼 더 쓸모가 없고 아직 닫지 않은 것은 묻지 않고 지우고 사용자에게 보고하며, 기록으로 다시 볼 것은 `date closed`로 닫는다. 링크 처리와 지우기 전의 확인은 document-temporality.md의 순서를 따른다.
5. 쓰기: 처음 보는 독자가 정확히 이해할 표준 표현으로, 지금 유효한 내용만 쓰고 경위는 뺀다. 의견에는 주체를, 외부에서 온 사실에는 출처를 단다. `epistemic-structure/`의 현재적 문서에 새로 쓰거나 바꾼 우리 결정에는 `(@<계정> 결정)`, `(AI 결정)`처럼 정한 주체를 달고 날짜는 달지 않는다(지향 문서는 날짜도 적는다). 기존 결정에 소급해 달지 않는다. 요약하거나 줄일 때 수치, 적용 범위, 조건, 상반된 견해, 위험을 빼지 않는다. `.md` 문서에는 YAML front matter(`date created`, `date modified`, `tags`)를 두고 새 문서에는 `description`을 단다. 태그는 걸렀을 때 의미 있는 묶음이 생기는 것만 단다.
   - 문서 간 참조는 본문에 녹인 링크로 쓰고, 따로 둘 때는 `ref:`(기대는 원천), `sub:`(범위의 일부를 맡긴 하위), `see:`(기대지 않는 부연)를 단다.
   - 앞 문장에서 따라 나오는 것을 부정형으로 다시 말하지 않고, 고치는 문서에서 보이면 지운다. 독자가 실제로 헷갈릴 자리에만 남긴다.
   - 일반 독자가 아는 약어(API, URL, PR 등)는 원문을 병기하지 않고, 줄임말은 피한다. "레포"는 문서마다 첫 등장에만 "레포(레포지토리)"로 쓴다.
6. 폴더와 이동: 새 폴더에는 `AGENTS.md`, `@AGENTS.md` 한 줄인 `CLAUDE.md`, 부모 문서, 첫 실체 문서를 같은 커밋에 둔다. 옮기거나 이름을 바꾸면 옛 경로와 이름을 `git grep -n "<옛 이름>"`으로 레포 전체(스킬, 코드 주석 포함)에서 찾아 링크, 디스크립터, `INDEX.yaml` 항목을 같은 커밋에서 고친다. 문서를 더하거나 지우면 부모 문서(`X.md`)의 설명이나 샘플 언급이 틀리게 되지 않았는지 보고 고친다. 범주 폴더 여럿을 함께 고치면 다섯 범주 가운데 빠진 곳이 없는지 본다. 새 문서면 그것이 필요한 사람이 먼저 여는 문서에서 링크로 닿는지 보고, 닿지 않으면 거기에 링크를 더한다.
7. 확인: 색인과 `date modified`는 커밋 전 훅이 고친다. 훅이 알린 것을 처리한다. 링크나 구조를 바꿨으면 `python3 AGENTS/epistemic-rules/tools/audit.py .`를 돌린다.

폐기: 현재적 문서는 폐기 표시를 달아 남기지 않고 지운다. 4단계에서 지우는 끝난 날짜 문서가 아니면, `epistemic-structure/`와 `worklog/`의 파일을 지우거나 대폭 재편하기 전에 사용자의 확인을 받는다.

막히거나 예외일 때 연다.

- 범주가 갈릴 때: [범주 판별](../../../epistemic-structure/AGENTS/epistemic-rules.md) "판별 규칙"
- 나눌지, 외부가 원본인 정보를 옮길지 모호할 때: [document-units.md](../../../AGENTS/epistemic-rules/document-units.md) "문서 분할 크기", "중복 금지"
- 끝난 문서를 지우거나 닫는 기준과 순서, 종결된 문서에 허용되는 편집, 날짜를 올리지 않는 경우: [document-temporality.md](../../../AGENTS/epistemic-rules/document-temporality.md) "날짜 프리픽스의 의미와 종결 신호", "date modified를 올리는 경우"
- front matter를 두지 않는 파일: [writing-style.md](../../../AGENTS/epistemic-rules/writing-style.md) "도구 전용 설정 파일 예외"
- 주체와 출처를 달지, 누구의 결정으로 적을지 모호할 때: [attribution-scope.md](../../../AGENTS/epistemic-rules/writing-style/attribution-scope.md)
- 따로 둔 참조의 표지가 모호할 때: [reference-markers.md](../../../AGENTS/epistemic-rules/writing-style/reference-markers.md) "따로 둔 참조는 이 문서가 대상에 기대는 방식으로 표지한다"
- 폴더의 예외(순차 분류, 나누지 않는 폴더): [folder-structure.md](../../../AGENTS/epistemic-rules/folder-structure.md) "폴더 구조와 디스크립터"
