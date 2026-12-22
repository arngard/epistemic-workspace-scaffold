---
date created: 2026-04-18
date modified: 2026-12-23
tags: [agents, git, 브랜치, epistemic-rules]
description: 트렁크 기반 개발, 작업마다 전용 워크트리를 쓰는 이유와 예외, 브랜치 이름과 type의 뜻
---

# 브랜치 전략

브랜치와 워크트리를 만들고 지우는 일은 [unit_task.py](tools/unit_task.py)의 `start`와 `cleanup`이 한다. 이 문서는 그 이유와 예외, 이름의 뜻을 정한다.

## 개발 모델

트렁크 기반 개발(trunk-based development)이다. 장기 브랜치는 `main` 하나다. 작업 브랜치는 단위 작업마다 따서 짧게 두고, 끝나면 머지한다. 보통 main 머지 1회가 브랜치 1개에 대응한다. 릴리스 브랜치가 필요하면 릴리스 시점에 main에서 딴다.

## 작업 공간

단위 작업은 그 브랜치 전용 워크트리에서 한다. 레포(레포지토리)의 주 워크트리(main worktree; git이 레포를 만들거나 클론할 때 생기는 첫 워크트리)는 `main`에 두고 다른 브랜치로 전환하지 않는다. 여러 세션이 주 워크트리 하나를 같이 쓰면 한쪽의 브랜치 전환이 다른 쪽의 HEAD를 바꾸고, 커밋하지 않은 변경이 서로 섞인다.

- 위치: 주 워크트리 바깥에 둔다. 안에 두면 레포를 훑는 도구(감사 스크립트, 검색, 테스트 수집, AI 도구의 지침 탐색)가 사본까지 읽는다. 인스턴스는 자리를 `AGENTS/git-checks.json`의 `worktree_dir`로 바꾼다 (ref: [git-hooks.md](git-hooks.md) "자손 설정").
- 손으로 만들 때: `git worktree add -b <브랜치> <경로> main`, 폴더 이름은 브랜치 이름의 `/`를 `-`로 바꿔 쓴다. 이어서 `git submodule update --init`을 실행한다. git이 추적하지 않는 파일(로컬 설정, 가상 환경, 무시 목록에 든 산출물)은 따라오지 않는다.
- 서브모듈: 워크트리에 받은 서브모듈은 그 워크트리 전용 레포다. 그 안에서 브랜치를 바꾸고 고쳐도 되지만, 푸시하지 않은 커밋은 워크트리와 함께 사라진다.
- 손으로 지울 때: 워크트리를 먼저, 브랜치를 나중에 지운다. `git worktree remove`가 거부하면 남길 것이 없음을 확인한 뒤에만 `--force`를 붙인다. `--force`는 커밋하지 않은 변경과 추적하지 않는 파일을 함께 지운다. 무시 목록에 든 파일은 `--force` 없이도, `unit_task.py cleanup`에서도 지워진다. 다른 세션이 만든 워크트리는 지우지 않는다.
- 예외: 파일을 바꾸지 않는 조회는 주 워크트리에서 해도 된다. 세션마다 워크트리를 만들어 주는 도구를 쓰면 그 워크트리와 위치를 따른다. 다른 프로그램이 정해진 경로의 주 워크트리를 직접 여는 레포처럼 워크트리가 맞지 않으면 인스턴스가 예외로 정한다.

## 브랜치 네이밍 룰

`<type>/YYMMDD-<짧은-설명>`이다. 날짜는 브랜치를 만든 날, 설명은 영문 소문자의 케밥 케이스다. 예: `feature/260414-event-queue`, `docs/260414-specification-update`.

## 작업 브랜치 type

`feature`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`, `research`, `data` 중 하나를 쓴다. `perf`는 동작을 바꾸지 않는 성능 개선, `build`는 빌드 체계와 외부 의존성, `ci`는 CI(continuous integration; 지속적 통합) 설정과 워크플로, `revert`는 앞선 변경의 되돌림, `research`는 분석과 실험, `data`는 외부 자료의 추가와 갱신이다.
