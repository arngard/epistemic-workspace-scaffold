---
name: semantic-audit
description: 문서 정합성의 의미 감사를 부르고 마감할 때 사용한다. 세션 시작 요약의 의미 감사 트리거가 충족일 때, 긴 세션 종료 전, 큰 변경 뒤, 사용자가 감사를 요청할 때 트리거된다.
---

# 의미 감사

명령은 워크스페이스 루트에서 돌린다. 윈도우에서는 `python3` 대신 `python`이나 `py -3`을 쓴다. `<T>`는 `AGENTS/epistemic-rules/tools`다.

1. 후보 수집: 작업 브랜치에서(세션 시작 요약의 트리거로 부르면 unit-task-start 스킬로 의미 감사의 단위 작업을 따로 시작한다) `python3 -B <T>/audit_candidates.py collect .`를 돌린다. 후보 파일의 경로가 첫 줄에 나온다.
2. 감사: 루트 `AGENTS.md`가 인스턴스 전용 감사자를 링크하면 그 감사자에, 없으면 epistemic-auditor 서브에이전트에 후보 파일의 경로와 이 레포(레포지토리)가 상류 자신인지를 알려 맡긴다. 그 정의를 불러오지 못하는 도구는 [.claude/agents/epistemic-auditor.md](../../agents/epistemic-auditor.md)의 본문을 작업자의 지시로 준다. 범위가 한 작업자에게 크면 문서 묶음으로 나누되, 문서 사이의 모순은 한 작업자가 범위 전체를 따로 본다.
3. 반박: 감사하지 않은 다른 작업자에게 발견 목록과 기준 문서만 주고, 발견마다 원문을 열어 틀렸음을 보이려 해 보게 한다. 결과는 확정, 기각, 확실하지 않음과 근거 문장이다. 감사자의 확신이나 내 의견은 주지 않는다.
   - 작업자를 띄울 수 없으면 2와 3을 직접 하고, 독립 판정이 없었음을 보고에 적는다.
4. 처리: 확정된 것은 고친다. 역할이 끝났고 아직 닫지 않은 계획 같은 날짜 문서는 [document-temporality.md](../../../AGENTS/epistemic-rules/document-temporality.md) "날짜 프리픽스의 의미와 종결 신호"의 순서로 묻지 않고 지운다. 그 밖의 삭제, 대폭 재편, 태그 병합과 삭제, 방향이 갈리는 것은 사용자에게 묻고, 사용자가 미룬 것은 작업 트리에 올린다. 상류 묶음과 상류가 출고한 스킬, 서브에이전트 정의의 문장은 자손에서 고치지 않고 상류 반영 후보로 알린다. 고친 뒤 `python3 -B <T>/audit.py .`를 돌린다.
5. 보고: 고친 것, 지운 문서와 옮겨 간 자리, 기각한 것, 사용자가 정할 것, 후보 파일의 머지 목록과 감사자가 낸 닫은 문서의 삭제 목록(둘 다 판정 없이, 승인하지 않은 머지나 확인하지 않은 삭제가 있는지 사용자가 대조하도록)을 알린다.
6. 기록: 4의 수정을 먼저 커밋한다. 감사만 하는 단위 작업이든 다른 작업의 마감이든, unit-task-finish 스킬의 `unit_task.py finish`까지 마친 뒤 `python3 -B <T>/audit_candidates.py close .`를 돌린다. STATUS의 의미 감사 행을 지금 시각(KST)으로 고치고 커밋 메시지를 낸다. 그 변경만 그 메시지로 커밋해 브랜치의 끝에 둔다. 제목은 바꿔도 되지만 마지막 문단의 trailer 줄은 그대로 둔다.
   - `unit_task.py merge`는 브랜치 끝 커밋의 trailer만 머지 커밋에 잇는다. 기록 커밋 뒤에 다른 커밋이 생겼으면 trailer 한 줄을 담은 파일을 `merge --body-file`로 준다. 원격에서 하는 머지는 머지 커밋 메시지의 마지막 문단에 trailer를 넣는다.
   - STATUS의 다른 행에 적을 KST 시각은 sh에서 `TZ=KST-9 date '+%F %T'`로 얻는다.

막히거나 예외일 때: [epistemic-auditor.md](../../../AGENTS/epistemic-rules/agent-roles/epistemic-auditor.md) "호출 시점", "기준점". 판정이 갈리면 [criteria.md](../../../AGENTS/epistemic-rules/agent-roles/epistemic-auditor/criteria.md)의 해당 항목.
