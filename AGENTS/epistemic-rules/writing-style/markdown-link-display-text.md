---
date created: 2026-07-06
date modified: 2026-12-23
tags: [agents, 규칙, 문서관리, epistemic-rules]
description: 마크다운 링크 표시텍스트가 가질 수 있는 형태와 부당한 형태. 감사가 표시텍스트 위반을 낼 때 본다
---

# 마크다운 링크 표시텍스트

문서 간 참조 링크 `[표시텍스트](대상)`에서 파일명이나 경로 형태의 표시텍스트는 링크 대상 자체를 가리켜야 한다. 폐지된 파일명이나 옛 경로가 표시텍스트로 남으면 링크가 깨지지 않은 채 독자를 오도한다. 감사가 이 형태의 표시텍스트를 검사한다. 공백 없이 `.md`로 끝나거나 `/`가 든 것, 날짜 프리픽스로 시작해 `.md`나 `/`로 끝나는 것(공백이 있어도)이 파일명 형태다.

다음 표기가 정당하다.

- 대상 파일명: `[AGENTS.md](daily/AGENTS.md)`.
- 대상 파일의 루트 기준 완전 경로: `[AGENTS/epistemic-rules/folder-structure.md](../../AGENTS/epistemic-rules/folder-structure.md)`.
- 링크 대상 문자열 그대로, 또는 링크를 둔 문서 기준으로 대상과 같은 경로: `[../knowledge/x.md](../knowledge/x.md)`, `[./x.md](x.md)`.
- 대상의 루트 기준 경로의 끝부분(`.`과 `..` 없이): `[agent-roles/epistemic-auditor.md](../../../AGENTS/epistemic-rules/agent-roles/epistemic-auditor.md)`.
- 폴더를 가리키는 링크의 폴더명: `[knowledge/](../knowledge/AGENTS.md)`, 그 폴더 안 문서의 `[knowledge/](AGENTS.md)` (대상은 그 폴더 자체나 그 폴더의 디스크립터, 색인).

없는 파일이나 대상과 다른 위치를 가리키는 표기는 부당하다.

- `[daily.md](daily/AGENTS.md)`: `daily.md` 파일은 없다. `.md`를 붙이면 파일명으로 읽히므로 별칭으로 쓰지 않는다.
- `[old/x.md](../knowledge/x.md)`, `[../knowledge/y.md](../knowledge/x.md)`: 파일명이 같거나 실존하는 파일이어도 대상과 다른 위치다.
- `[knowledge/AGENTS.md](../knowledge/)`: 폴더를 가리키는 링크에는 폴더명(`knowledge/`)을 쓴다.

자유 문구는 서술 문장의 일부에 링크를 걸 때와 대상 문서의 제목을 쓸 때만 쓴다. 서술형 문구가 파일명 형태로 읽히면 표현을 바꾼다. 표시텍스트는 실제 이름(공백 포함)으로 쓰고 `%20`은 링크 대상에만 쓴다.
