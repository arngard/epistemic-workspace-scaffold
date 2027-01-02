---
date created: 2026-04-18
date modified: 2027-01-02
tags: [agents, 워크스페이스, epistemic-rules]
description: 워크스페이스의 고정 골격과 콘텐츠의 구분, 하위 문서 폴더 규칙, 최상위 폴더 구조, 문서와 코드가 나눠 맡는 명세
---

# 워크스페이스 구조

하나의 레포(레포지토리)를 워크스페이스로 다루면서, 그 안에 설계 문서와 프로젝트를 모두 포함한다.

## 네이밍 규칙: 워크스페이스 scaffolding과 콘텐츠

- 워크스페이스 scaffolding(골격): 워크스페이스를 처음 세팅할 때 만들어지는 고정 골격으로, 정보가 어디에 놓이는지를 정한다. 프로젝트 수명 동안 추가되거나 사라지지 않는다. 루트에는 골격만 두고, `evidence/` 안에는 `reference/`와 `experiments/`만, `epistemic-structure/` 안에는 다섯 범주만 두며, `ontology/` 안에는 네 구성 요소 폴더(`entity/`, `relation/`, `abstract/`, `function/`)를 둔다.
- 콘텐츠: 작업하면서 생기고 변하는 실제 산출물이다. 범주 폴더와 `implementation/`, `evidence/reference/`, `evidence/experiments/` 안에서 시작하므로 골격과 같은 층에 섞이지 않는다.

콘텐츠와 같은 층에 놓이는 운영 파일(`AGENTS.md`, `CLAUDE.md`, `AGENTS/`, `INDEX*.md`, `INDEX.yaml`)은 대문자 이름으로 구분된다.

### 하위 문서 폴더 규칙

문서를 하위 문서로 나눌 때는 상위 문서와 같은 이름의 폴더에 하위 문서를 넣는다. 예: `pr-workflow.md`의 하위 문서는 `pr-workflow/`에 둔다. 자식이 또 자식을 가지면 같은 규칙을 되풀이한다(`X.md`, `X/Y.md`, `X/Y/Z.md`).

- 분류용 하위 폴더도 부모 문서를 둔다(`X.md` + `X/`). 순차 분류와 이름이 연, 연월, 연월일인 폴더는 예외다 (ref: [folder-structure.md](folder-structure.md) "폴더 구조와 디스크립터").
- 자식 파일명에 부모 이름을 프리픽스로 반복하지 않는다. 폴더 경로가 계층 맥락을 준다. 하이픈 나열(`X-sub.md`)이나 부모명과 다른 폴더명(`X.md` + `other/`)은 쓰지 않는다.
- 동명 문서-폴더 쌍은 하위 문서 묶음 관계의 예약 신호다. 그 관계가 아닌 파일과 폴더에 같은 이름을 쓰면 계층 관계로 오독된다.
- 새 하위 폴더에 함께 둘 것은 [folder-structure.md](folder-structure.md) "폴더 구조와 디스크립터", 이동과 이름 변경은 같은 문서 "폴더, 파일 이동 시 연쇄 갱신"을 따른다.

## 최상위 구조

```
(workspace-root)/                      <- 워크스페이스 루트
├── AGENTS.md                           <- AI 에이전트 공통 지침 (모든 도구의 진입점)
├── AGENTS/                             <- 규범 폴더(상류 묶음 `epistemic-rules`)
├── worklog.md                          <- 부모 문서: X.md는 같은 이름 폴더 X/를 소개한다 (이하 같음)
├── worklog/                            <- 작업 상태, 작업 트리
├── evidence.md
├── evidence/                           <- 지식과 결정이 기대는 증거
│   ├── reference.md
│   ├── reference/                      <- 밖에서 받은 원자료를 고치지 않고 보관하는 영역
│   ├── experiments.md
│   └── experiments/                    <- 우리가 직접 시험, 관찰한 결과의 기록
├── epistemic-structure.md
├── epistemic-structure/                <- 코드로 표현할 수 없는 지식
│   ├── ontology.md
│   ├── ontology/                       <- 개념의 정의 ("우리가 쓰는 개념은 무엇이고 어디까지인가")
│   │   ├── entity.md, entity/          <- 개체 하나의 정의와 하위 속성
│   │   ├── relation.md, relation/      <- 개체 사이의 관계
│   │   ├── abstract.md, abstract/      <- 여러 개체를 묶는 상위 유형
│   │   └── function.md, function/      <- 개체 하나의 기능이나 현상
│   ├── knowledge.md
│   ├── knowledge/                      <- 확인한 사실, 환경, 벤치마크 ("세상이 어떠한가")
│   ├── direction.md
│   ├── direction/                      <- 지향: 목적, 원칙 ("무엇을 추구하는가")
│   ├── strategy.md
│   ├── strategy/                       <- 진단과 방안, 그 근거 ("왜 이렇게 하기로 했는가")
│   ├── specification.md
│   └── specification/                  <- 명세 ("무엇이 어떻게 되어야 하는가")
├── implementation.md
└── implementation/                     <- 구현 프로젝트들 (프로젝트마다 하위 폴더)
    ├── <project-A>/                    <- 각 프로젝트의 실제 소스 (또는 서브모듈 포인터 등)
    └── <project-B>/
```

새 문서의 범주는 [범주 판별](../../epistemic-structure/AGENTS/epistemic-rules.md) "판별 규칙"으로 정한다.

## 문서와 코드의 역할 분담

`epistemic-structure/`에는 코드로 표현할 수 없는 것만 둔다. 개념의 정의, 확인한 사실, 지향과 결정 근거, 상위 수준의 구조 결정이 이에 해당한다. 구현이 시작되면 모듈의 상세 스펙(인터페이스 시그니처, 데이터 타입, 에러 계약)은 코드 자체가 명세가 되므로, 코드와 1:1로 대응하는 대규모 명세 문서를 따로 유지하지 않는다. 문서에서 코드의 동작을 설명하거나 맥락을 제공하는 것은 무방하다. 확정된 추상화 레이어의 보호는 [구현 폴더 규범](../../implementation/AGENTS/epistemic-rules.md) "로컬 규칙"에 있다.
