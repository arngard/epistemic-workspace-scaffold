---
date created: 2026-07-06
date modified: 2026-12-23
tags: [agents, 절차, git, epistemic-rules]
description: PR의 본문, 자기 검토, 속성이 갖출 기준과 그 이유. 실행 단계는 pr-create와 pr-respond 스킬에 있다
---

# PR 워크플로

단위 작업의 main 머지를 PR로 진행할 때의 기준이다. 실행 단계의 정본은 [pr-create](../../.claude/skills/pr-create/SKILL.md)와 [pr-respond](../../.claude/skills/pr-respond/SKILL.md) 스킬이다. 단위 작업 밖에서 기존 PR에 대응할 때도 같은 기준을 쓴다. PR로 할지는 [merge-types.md](unit-task-workflow/merge-types.md) "타입 결정"이 정한다. 사용자의 PR Approve가 단위 작업 종료의 머지 결정에 해당한다.

## 본문 형식

- `## 배경`: 이전의 관련 PR, 이슈, 메일, 채팅 결정, 이 PR을 부른 상황, 이해에 필요한 메타 정보. 비면 리뷰어가 변경만 보고 의도와 맥락을 추론해야 해 리뷰 품질이 떨어진다.
- `## 변경`: 변경 사항의 나열. 단순하면 목록으로 충분하고, 분량이 크거나 영역이 갈리면 `### 소제목`으로 나눈다.
- 그 밖의 절(검토 체크리스트, 별도 작업으로 등재한 것 등)은 자유롭게 더한다.

## 제출 전 자기 검토

- 머지할 때 더 고칠 것이 없는 상태여야 한다. 작업 완료를 뜻하는 워크로그 갱신(작업 트리, 필요하면 STATUS)도 이 PR의 커밋에 든다. 머지 뒤 이 PR과 의미가 합쳐질 정정이 남으면 단위 작업의 경계가 어긋난다.
- 본문은 PR을 처음 보는 외부 관찰자(협업자, 리뷰 봇, 나중의 본인)에게 의도, 계기, 변경 영역을 전해야 한다. 자기 작업을 스스로 검토하면 사각이 남으므로 이 검토를 서브에이전트에 맡길 수 있다.

## 속성 할당

- 담당자: PR의 작업자이자 검토 책임자다. AI가 PR을 만들었으면 작업을 의뢰한 사용자다.
- 라벨: 변경 종류 라벨은 [branch-strategy.md](branch-strategy.md) "작업 브랜치 type"과 통일하고, 영역 라벨을 더한다.

## 하위 문서

- [review-response.md](pr-workflow/review-response.md): 스레드에만 답하는 이유, 잘못 단 코멘트의 정정, 원격에서 지울 수 있는 것. 코멘트를 정정하거나 지울 때 읽는다.
- [active-review-loop.md](pr-workflow/active-review-loop.md): 리뷰 확인을 예약하는 이유와 고르는 기준, 게시와 수정의 알림 차이. 확인 예약이 막히거나 이미 낸 본문을 고칠 때 읽는다.
