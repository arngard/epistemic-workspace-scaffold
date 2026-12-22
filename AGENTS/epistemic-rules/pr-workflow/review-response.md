---
date created: 2026-07-06
date modified: 2026-12-23
tags: [agents, 절차, git, epistemic-rules]
description: 리뷰 코멘트에 스레드로만 답하는 이유, 잘못 단 코멘트의 정정, 스레드의 결론을 옮겨 적지 않는 이유
---

# 리뷰 코멘트 응답

[pr-workflow.md](../pr-workflow.md)의 하위 문서다. 실행 단계와 명령은 [pr-respond](../../../.claude/skills/pr-respond/SKILL.md) 스킬, 멘션과 AI 시그니처는 [external-communication.md](../external-communication.md)에 있다.

## 응답 위치: 스레드 reply

인라인 리뷰 코멘트에는 작성자가 누구든 그 스레드의 답글로 답한다. `gh pr comment`가 만드는 PR 본체의 코멘트는 리뷰 스레드와 별개의 평면에 놓여, 문맥이 섞이고 추적이 어려워진다. 머지 알림이나 후속 작업 안내처럼 PR 전체에 새 코멘트를 다는 것이 분명할 때만 쓴다.

## 잘못 단 코멘트의 정정

PR 본체에 잘못 단 코멘트는 ID를 조회해(`gh api repos/{owner}/{repo}/issues/<번호>/comments`) 지우고(`gh api repos/{owner}/{repo}/issues/comments/<id> -X DELETE`) 스레드에 다시 단다. 인라인 리뷰 코멘트의 ID는 다른 엔드포인트(`pulls/<번호>/comments`)에서 조회하며, 코멘트 URL 끝 `#discussion_r<숫자>`의 숫자와 같다.

지우는 원격 조작(`-X DELETE` 등)은 이번 작업에서 AI가 스스로 만든 것에만 한다. 사용자, 다른 개발자, 봇이 단 코멘트나 다른 원격 리소스는 사용자의 확인을 받는다 (ref: [original-protection-principle.md](../original-protection-principle.md)).

## 스레드 안 토론은 그 스레드가 SSOT

스레드에서 난 토론, 결론, 정정은 그 스레드를 SSOT(single source of truth; 단일 진실 공급원)로 본다. PR 본문, 다른 코멘트, 외부 문서에는 다시 풀어 쓰지 않고 그 스레드의 URL을 링크한다. 두 평면에 적으면 한쪽만 갱신됐을 때 결론을 추적할 수 없고, 시간순으로 이어진 토론의 흐름이 사라진다.
