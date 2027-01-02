---
date created: 2026-11-03
date modified: 2027-01-02
tags: [규칙, git, 도구, epistemic-rules]
description: git 훅의 연결, 자손 설정 AGENTS/git-checks.json의 형식과 예, 공개 경계 목록의 설정, 막혔을 때의 예외 처리, 훅이 막지 못하는 경우와 그때 할 일
---

# git 훅

되돌리기 어려운 위반을 커밋, 머지, 푸시 시점에 막고, 기계가 고칠 수 있는 것은 고치고, 판단이 필요한 것은 알린다. 실수를 막는 장치이지 보안 경계가 아니다.

- 막는 것: main에 머지가 아닌 커밋(서브모듈 포인터만 바꾸는 커밋과 등록한 예외는 뺀다)과 그런 커밋이 든 푸시, 원격 main의 강제 푸시와 삭제, `evidence/reference/` 원본의 수정, 삭제, 이동, 공개 경계 위반, main 머지에서 형식 감사 위반과 [main 머지 검사](main-merge-checks.md) 실패.
- 고치는 것: 바뀐 문서의 `date modified`, 스킬 사본(`.claude/skills/` -> `.agents/skills/`), 폴더 색인. 머지 커밋에서는 색인만 확인하고, 낡았으면 멈춘다.
- 알리는 것: 동결 문서의 변경과 삭제, 완료 마크 없이 지운 작업 노드, 착수 등재가 없는 브랜치의 머지, 머지 뒤 남은 브랜치와 워크트리.

판정의 세부와 예외는 [git_checks.py](tools/git_checks.py)의 docstring과 [hooks/pre-commit](tools/hooks/pre-commit)의 머리 주석에 있다.

## 막혔을 때

훅이 이유와 다음에 칠 명령을 낸다. 그 안내를 따르고 `--no-verify`로 넘기지 않는다. 안내만으로 정해지지 않는 것은 다음과 같다.

- main 커밋이 막히면 `unit_task.py start`로 워크트리를 만들고 변경을 옮긴다. 옮길 파일의 변경을 모두 스테이지한 뒤 주 워크트리의 루트에서 차례로 실행한다. 임시 파일은 레포(레포지토리) 밖의 절대 경로로 적고, 마지막 명령은 앞의 둘이 성공한 뒤에만 친다. 주 워크트리에서 그 변경을 지우는 명령이다.

  ```
  git diff --cached --binary --output=<임시 파일>
  git -C <새 워크트리> apply --index <임시 파일>
  git restore --staged --worktree -- <옮긴 파일...>
  ```

- `evidence/reference/` 원본의 변경은 사용자가 정한 것일 때만 커밋 메시지에 `Reference-Change: <사유>` 줄을 넣어 통과시킨다.
- main 머지가 막히면 `git merge --abort`로 거두고 작업 브랜치에서 고친 뒤 다시 머지한다. main 위에서 고쳐 마치지 않는다. 거두면 손으로 푼 충돌 내용도 사라지므로, 충돌을 풀었으면 그 파일을 먼저 레포 밖에 복사해 두고 작업 브랜치에 main을 머지해 거기서 푼다. 색인이 낡아 멈춘 머지만 `git commit`으로 마친다.
- 감사는 머지 시점의 작업 트리를 본다. git이 무시하지 않는 미추적 초안의 위반도 main 머지를 막으므로, 초안을 고치거나 `.tmp/`로 옮긴다.

## 연결

클론마다 `core.hooksPath`를 도구 폴더의 `hooks`로 맞춘다. 설치 명세의 `hooks-path` 항목이 값을 정하고 [workspace-setup 스킬](../../.claude/skills/workspace-setup/SKILL.md)이 적용한다. 이 묶음을 서브모듈로 포함한 레포에서는 서브모듈 안의 `hooks` 폴더가 된다.

- 자기 훅 폴더가 있는 레포는 그 폴더의 같은 이름 훅마다 [hooks/](tools/hooks/)의 훅을 인자와 표준 입력을 그대로 넘겨 부르고, 0이 아닌 종료 코드를 그대로 낸다. 대상은 `pre-commit`, `pre-merge-commit`, `prepare-commit-msg`, `commit-msg`, `pre-push`, `post-merge`다.
- 훅은 레포의 코드를 자동으로 실행한다. 머지로 새로 들어온 훅, 감사 확장, main 머지 검사도 그 머지에서 돈다. 신뢰하지 않는 레포에서는 연결하지 않는다.
- Python 3.9 이상을 찾지 못하면 훅은 커밋을 막는다.
- 원격에 없는 서브모듈 커밋을 가리키는 푸시는 훅이 아니라 git 설정 `push.recurseSubmodules`의 `check`가 막는다. 설치 명세의 `push-submodules` 항목이 맞춘다. 받지 않은 서브모듈은 확인하지 못하고 통과한다. 이 설정은 서브모듈의 원격 브랜치만 보므로, 원격에 태그로만 있는 커밋도 막는다. `git -C <서브모듈> ls-remote --tags origin`에 그 커밋이 있으면 그 푸시만 `git push --recurse-submodules=no`로 한다. `unit_task.py merge`가 여기서 멈췄으면 푸시를 손으로 한 뒤 같은 명령을 다시 실행한다.

## 자손 설정

자손의 고유 사정은 훅을 고치지 않고 레포 루트의 `AGENTS/git-checks.json`에 적는다. 파일이 없으면 예외가 없고, 비공개이며, 워크트리는 `../<주 워크트리 폴더 이름>.worktrees/`에 둔다. 키는 모두 선택이고, 모르는 키나 어긋난 형식이 있으면 이 설정을 읽는 점검이 막는다.

```json
{
  "main_commit_exceptions": [
    {
      "author": "data-bot",
      "message": "data: \\d{4}-\\d{2}-\\d{2} .+",
      "paths": ["evidence/reference/feed", "worklog/feed-log.md"]
    }
  ],
  "public": true,
  "worktree_dir": "../worktrees"
}
```

- `main_commit_exceptions`: main에 직접 커밋해도 되는 경우다. 작성자 이름이 같고, 메시지 첫 줄 전체가 정규식에 맞고, 바뀐 파일이 모두 `paths`(파일이나 폴더의 루트 상대 경로) 안에 있을 때만 통과한다. 정해진 명령이 만드는 커밋에만 쓰고, 그 명령이 바꾸는 경로만 적는다. 사람이 하는 작은 수정을 위해 등록하지 않는다.
- `public`: 공개 레포면 `true`로 둔다. 공개 경계 목록이 없는 클론에서 푸시할 때마다 알린다.
- `worktree_dir`: `unit_task.py start`가 워크트리를 만들 자리다. 주 워크트리 기준의 상대 경로이며 주 워크트리 바깥이어야 한다.

## 공개 경계 목록

공개하지 않을 문자열(비공개 레포의 이름, 개인 정보 등)은 공개 레포에 적을 수 없으므로 레포 밖의 파일에 둔다. UTF-8로 한 줄에 문자열 하나를 적고, 빈 줄과 `#`으로 시작하는 줄은 건너뛴다. 대소문자는 가리지 않는다. 클론마다 다음으로 가리킨다.

```
git config --local epistemic.denylist <목록 파일의 경로>
```

전역 git 설정의 값은 읽지 않는다. 가리킨 파일이 없으면 푸시를 막는다. 푸시할 커밋이 더한 줄과 파일 경로, 커밋 메시지, 주석 태그의 메시지, 브랜치와 태그 이름을 본다. 글자가 같은 것만 잡으므로, 돌려 쓴 말이나 목록에 없는 사정은 쓰는 쪽이 가린다. 이미 공개된 것은 되돌리지 못한다.

## 훅이 막지 못하는 경우

- 연결하지 않은 클론, 훅 폴더가 없는 클론(초기화하지 않은 서브모듈 등): 어떤 훅도 돌지 않고 git이 알리지 않는다. 세션 시작 요약의 "환경 갱신"이 연결을 점검한다.
- `--no-verify` 커밋, cherry-pick, revert: 커밋 전 훅과 메시지 훅을 건너뛴다. 색인, 날짜, `evidence/reference/` 보호가 빠진다. main 직접 커밋은 이때도 막힌다. 푸시의 `--no-verify`는 푸시 점검을 모두 건너뛴다.
- 부분 스테이징과 경로를 지정한 커밋(`git commit -- <경로>`): 커밋에 낡은 색인이 들 수 있고 날짜와 스킬 사본이 고쳐지지 않는다.
- 원격 저장소의 화면에서 하는 머지(PR 머지), fast-forward 머지, `--squash` 머지: 형식 감사와 main 머지 검사가 돌지 않는다. 머지 전에 작업 브랜치에서 `audit.py`와 `AGENTS/main-merge-checks/`의 검사를 손으로 돌린다. 머지 뒤에는 그 결과를 체크아웃해 `build_index.py --dry-run`과 `audit.py`를 돌리고, 낡은 색인이 나오면 작업 브랜치에서 다시 만든다.
- 서브모듈의 훅을 쓰는 레포에서 서브모듈 포인터만 바뀌는 머지: 새 포인터에 맞추기 전의 옛 훅으로 돈다. 서브모듈을 새 포인터에 맞춘 뒤 위와 같이 확인한다.
