---
date created: 2026-04-18
date modified: 2027-01-02
tags: [소개]
description: 스캐폴드의 취지, 구조, 사용법 소개
---

한국어 | [English](README.en.md)

# Epistemic Workspace Scaffold

문서를 인식론적 범주로 나누는 워크스페이스 골격. 인간과 AI가 함께 일할 때 상위 의도와 근거가 유실되지 않게 한다. 설계 문서를 다섯 범주로 분류한다.

- Ontology: 우리가 쓰는 개념은 무엇이고 어디까지인가
- Knowledge: 세상이 어떠한가
- Direction: 무엇을 추구하는가
- Strategy: 왜 이렇게 하기로 했는가
- Specification: 무엇이 어떻게 되어야 하는가

왜 이렇게 하는가는 [AGENTS/epistemic-rules/why-epistemic-workspace.md](AGENTS/epistemic-rules/why-epistemic-workspace.md), 운영 지침과 원칙은 단일 진입점 [AGENTS.md](AGENTS.md)를 본다.

## 구조

```
(workspace-root)
├── AGENTS               <- 에이전트 운영 규범 (진입점은 AGENTS.md)
├── worklog              <- 작업 상태
├── evidence             <- 지식과 결정이 기대는 증거
│   ├── reference        <- 밖에서 받은 원자료 (고치지 않음)
│   └── experiments      <- 직접 시험하고 관찰한 결과의 기록
├── epistemic-structure  <- 코드로 표현할 수 없는 지식
│   ├── ontology         <- 개념의 정의
│   ├── knowledge        <- 확인한 사실
│   ├── direction        <- 목적과 원칙
│   ├── strategy         <- 진단과 방안, 그 근거
│   └── specification    <- 명세
└── implementation       <- 구현 프로젝트들 (프로젝트마다 하나)
    ├── <project-A>
    └── <project-B>
```

## 사용법

스캐폴드를 가져오는 방식은 둘이다.

- 상류와 연결하는 방식: GitHub fork나 clone으로 스캐폴드 이력을 받고, 원본을 `upstream` 원격으로 연결한다. 클론이면 `git remote rename origin upstream`으로 원본 원격의 이름을 `upstream`으로 바꾸고 자기 레포(레포지토리)를 `origin`으로 추가한다. fork면 `git remote add upstream https://github.com/arngard/epistemic-workspace-scaffold.git`로 추가한다. 부모의 개선은 AI에게 상류 흡수를 요청해 받는다. AI가 작업 브랜치에서 `upstream/main`을 머지하고 이 레포의 문서와 맞춰 본다(see: [upstream-absorb 스킬](.claude/skills/upstream-absorb/SKILL.md)).
- 이력 없이 가져오는 방식: GitHub template으로 레포를 만들거나 기존 프로젝트에 파일을 복사한다. 스캐폴드 이력을 받지 않으므로 상류 개선을 머지로 받을 수 없다.

스캐폴드 이력을 받았다면 `upstream` 연결은 고를 수 있는 선택지가 아니라 시작 상태다. 감사는 이 연결로 상류 커밋과 자기 커밋을 구분한다. 고른 방식과 이유는 결정 문서로 남긴다.

가져온 뒤에는 첫 커밋 전에 AI에게 환경 설치를 요청한다. AI가 설치기로 git 훅 연결 같은 클론 설정을 점검하고, 바뀔 내용을 보인 뒤 맞춘다(see: [workspace-setup.md](AGENTS/epistemic-rules/workspace-setup.md) "처음 설치"). 공개 레포면 공개하지 않을 문자열을 푸시 때 막는 목록도 설정한다(see: [git-hooks.md](AGENTS/epistemic-rules/git-hooks.md) "자손 설정", "공개 경계 목록"). 이어서 워크스페이스 폴더 이름을 프로젝트에 맞게 바꾸고, `worklog/TASK_TREE.md`의 "워크스페이스 초기 세팅" 체크리스트를 따르며, AGENTS.md의 "이 워크스페이스의 정체" 절을 프로젝트에 맞게 특수화한다. 그 밖의 상속 자산을 바꿀 때는 [AGENTS/epistemic-rules/instance-specialization.md](AGENTS/epistemic-rules/instance-specialization.md)를 따른다.

## 더 읽을 거리

- see: [AGENTS/epistemic-rules/why-epistemic-workspace.md](AGENTS/epistemic-rules/why-epistemic-workspace.md) - 설계 철학과 근거
- see: [AGENTS/epistemic-rules/workspace-and-project-structure.md](AGENTS/epistemic-rules/workspace-and-project-structure.md) - 구조 근거
- see: [epistemic-structure/AGENTS/epistemic-rules.md](epistemic-structure/AGENTS/epistemic-rules.md) "판별 규칙" - `epistemic-structure/` 분류 기준
