---
date created: 2026-10-26
date modified: 2026-12-23
tags: [implementation, epistemic-rules]
---

# 구현 폴더 규범

## 로컬 규칙

- 프로젝트 폴더 이름은 가급적 해당 프로젝트의 원격 레포(레포지토리) 이름을 고려하여 짓는다.
- 하위 프로젝트(서브모듈 포함)를 고칠 때는 그 프로젝트 자체의 지침을 따르고, 워크스페이스를 가로지르는 규칙(정보 경계, 브랜치와 PR 흐름, 공개와 비공개 경계)도 지킨다.
- 프로젝트별 기술 스택, 빌드 방법 등의 안내는 각 프로젝트 폴더 안의 문서(해당 프로젝트의 README 등)에 둔다.
- 코드나 빌드 설정을 만들거나 고치기 전에 [코딩 지침](epistemic-rules/coding-guidelines.md), 프로젝트 고유 규약 [conventions.md](../../epistemic-structure/specification/conventions.md)와 핵심 제약 [core-constraints.md](../../epistemic-structure/specification/core-constraints.md), 걸리는 명세를 읽는다. 도메인 클래스를 설계하기 전에는 [ontology/](../../epistemic-structure/ontology/INDEX.md)에 그 개념의 정의가 있는지 본다.
- 확정된 추상화 레이어에는 `[to:@AGENT: 확정된 추상화 레이어]` 형식의 공용 태그 주석을 달아 변경을 통제한다 (ref: [agent-tag-format.md](../../AGENTS/epistemic-rules/agent-tag-format.md)).
