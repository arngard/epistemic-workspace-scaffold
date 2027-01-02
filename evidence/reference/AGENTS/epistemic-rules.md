---
date created: 2026-10-26
date modified: 2027-01-02
tags: [reference, epistemic-rules]
description: 받은 자료를 고치지 않는 원칙과 자료의 등록, 처리 상태 표기
---

# 자료 폴더 규범

## 운용 원칙

- 자료(`AGENTS.md`, `CLAUDE.md`, `AGENTS/`, 색인 파일 같은 운영 파일 제외)는 처리 후에도 삭제, 수정, 이동하지 않는다. 파생 문서가 바뀌어도 언제든 원본으로 되돌아갈 수 있어야 한다. 커밋 훅이 원본의 변경을 막는다. 사용자가 정한 변경이면 커밋 메시지에 `Reference-Change: <사유>` 줄을 넣는다.
- 자료는 외부 증거로서 범주 사이 링크의 순서에서 맨 앞에 있다. 파생 문서(`epistemic-structure/` 아래)는 자료를 링크한다.
- `evidence/reference/INDEX.yaml`의 `status`가 자료별 처리 진척의 SSOT(single source of truth; 단일 진실 공급원)다. 별도 처리 로그 파일은 두지 않는다. 새 자료가 들어오면 항목을 더하고, 처리하면 `status`를 바꾼다. 처리 단계는 [ingest 스킬](../../../.claude/skills/ingest/SKILL.md)에 있다.
- 세션 시작 요약과 [색인](../INDEX.md)에 `미등록`으로 보이는 자료는 새로 들어온 미처리 자료다. `INDEX.yaml` 항목의 대상 자료가 없다는 경고는 원본이 사라졌다는 뜻이므로 사용자에게 알린다.
- 자료 폴더 하나에 파일이 계속 쌓여 진척을 기록해야 하면 [reference-folder.md](epistemic-rules/reference-folder.md)를 읽는다.

## 처리 상태 표기

`status` 필드에 다음 중 하나를 적는다.

- `처리 대기`: 등록됐지만 파생 문서로 통합되지 않음.
- `처리됨`: 파생 문서로 통합 완료.
- `사용자 의견 필요`: 처리 방향이 모호해 사용자 확인 대기. 보류한 자료가 기록에서 조용히 사라지지 않게 한다.
- `보관용`: 즉각 통합 대상이 아니지만 추후 참조 가능성을 위해 보관.
