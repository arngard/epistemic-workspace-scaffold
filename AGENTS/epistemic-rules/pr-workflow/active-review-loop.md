---
date created: 2026-07-06
date modified: 2026-12-23
tags: [agents, 절차, git, epistemic-rules]
description: PR을 낸 뒤 리뷰, 체크, 충돌을 스스로 확인하는 이유와 확인을 예약하는 기준, 본문 수정이 알림을 내지 않는 문제
---

# 제출 후 능동 리뷰 확인

[pr-workflow.md](../pr-workflow.md)의 하위 문서다. 실행 단계는 [pr-create](../../../.claude/skills/pr-create/SKILL.md) 스킬의 예약 단계와 [pr-respond](../../../.claude/skills/pr-respond/SKILL.md) 스킬에 있다.

## 이중 채널 감지

리뷰(자동 리뷰 봇, 사용자, 다른 개발자)와 자동 체크는 PR을 낸 뒤 시간차를 두고 도착하고, main이 나아가면 충돌이 생긴다. 그래서 리뷰, 체크 결과, 머지 가능 상태 셋을 모두 스스로 확인해야 머지까지 이어진다.

- 환경이 PR 상태 알림을 주면 그것으로 충분하다. 없으면 webhook 대기와 10분 뒤 확인 예약을 함께 둔다. webhook은 보이지 않게 누락되거나 늦고 세션을 깨우지 못할 수 있어, 예약한 확인이 안전망이 된다.
- 10분은 자동 리뷰 봇의 첫 응답이 들어오는 시점에 가깝다. 5분 뒤 확인은 헛되이 끝나는 일이 잦다.
- 예약하는 도구는 환경마다 다르다(세션을 깨우는 도구, 외부 cron, GitHub Actions의 scheduled workflow 등). 전혀 없을 때만 사용자에게 부탁한다.
- 예약하지 않은 채 나중에 확인하겠다고 쓰면 거짓 약속이 된다. 턴이 끝나면 스스로 깨어나지 못한다.

충돌을 rebase와 강제 푸시로 풀지 않는 것은 공유된 브랜치의 이력을 고쳐 쓰기 때문이다 (ref: [original-protection-principle.md](../original-protection-principle.md)).

## 새 게시와 수정의 알림 차이

PR 본문이나 제목의 수정은 GitHub 알림을 새로 내지 않는 경우가 많다. 특히 자동 리뷰 봇은 PR을 열 때만 동작한다. 비어 있던 본문을 채운 것처럼 의미가 크게 바뀌면 PR을 닫았다가 다시 열거나 새 코멘트로 알린다. 오탈자나 표현의 정정은 그대로 둔다.
