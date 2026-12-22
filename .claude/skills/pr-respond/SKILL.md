---
name: pr-respond
description: 열린 PR의 리뷰 코멘트, 자동 체크 실패, 머지 충돌, 상태 점검, 승인 뒤 머지에 대응할 때 사용한다. 자동 실행 세션이 기존 PR을 맡을 때도 여기에 든다.
---

# PR 대응

명령의 `{owner}/{repo}`는 `gh`가 현재 레포(레포지토리)로 채운다. `gh`가 없으면 GitHub의 MCP(Model Context Protocol; 모델과 외부 도구를 잇는 규약) 도구 `pull_request_read`(`get`, `get_reviews`, `get_review_comments`, `get_check_runs`)로 조회한다.

1. 상태를 모은다: `gh pr view <번호> --json reviewDecision,reviews,comments,mergeable,mergeStateStatus,statusCheckRollup`과 `gh api repos/{owner}/{repo}/pulls/<번호>/comments`.
2. 체크가 실패하면 먼저 처리한다. `gh pr checks <번호>`와 `gh run view <run-id> --log-failed`로 원인을 본다. 내 변경이 원인이면 이 PR에서 고친다. 아니면 이 작업에 드는지 가려, 들면 여기서 고치고, 고칠 수 없는 장애나 다른 일이면 사용자에게 알리고 방향을 묻는다. 실패를 둔 채 리뷰 응답이나 머지로 넘어가지 않는다.
3. 리뷰마다 바로 처리한다.
   - 받아들일 지적은 이 PR에서 고쳐 커밋하고 답한다.
   - 반박은 근거(공식 문서, 실제로 확인한 결과)를 들어 답한다.
   - 어떻게 할지 모호하면 그 스레드에서 사용자를 멘션해 결정을 묻는다. 머지나 롤백을 스스로 정하지 않는다.
4. 인라인 코멘트의 답은 그 스레드에만 단다. `gh pr comment`는 리뷰의 답에 쓰지 않는다. 첫 줄에 상대를 모두 `@계정`으로 멘션하고, 끝에 한 줄 띄워 `Generated with <AI 이름>`을 단다. 스레드에서 난 결론은 다른 곳에 옮겨 적지 않고 링크한다.

   `gh api repos/{owner}/{repo}/pulls/<번호>/comments/<코멘트 id>/replies -F body=@<파일>`

5. 충돌하면 작업 워크트리에서 `git fetch origin`과 `git merge origin/main`으로 풀고 푸시한다. 양쪽 변경의 뜻을 살려 합치고, 갈리면 사용자에게 묻는다. 공유한 브랜치를 rebase하거나 강제 푸시하지 않는다.
6. 푸시하면 체크가 다시 돌고 리뷰가 더 달릴 수 있다. pr-create 스킬 6단계처럼 다음 확인을 예약하고, 머지할 때까지 1단계부터 되풀이한다.
7. 사용자가 승인하고(PR Approve 또는 대화의 명시적 결정) 모든 체크가 성공하면 머지한다. PR을 만든 뒤 커밋이 더해졌으면 먼저 작업 브랜치에서 pr-create 스킬 2단계의 감사와 검사를 다시 돌려 통과시킨다. 명령은 `gh pr merge <번호> --merge`다. 머지 커밋이 있어야 정리 도구가 머지된 브랜치로 본다. 의미 감사를 받은 브랜치면 `--body`로 `Semantic-Audit: clean`을 넣는다. 주 워크트리에서 `git pull --no-rebase origin main` 뒤 `python3 AGENTS/epistemic-rules/tools/unit_task.py cleanup <브랜치>`를 실행한다(윈도우는 `python` 또는 `py`). 원격 머지는 훅을 거치지 않았으므로 같은 폴더의 `build_index.py . --dry-run`과 `audit.py .`도 실행해, 낡은 색인이나 위반이 있으면 새 작업 브랜치에서 고친다. 이 레포가 서브모듈이면 unit-task-finish 스킬의 상위 레포 포인터 단계(8단계)를 잇는다.

막히거나 예외일 때: 코멘트를 잘못 달았거나 원격의 것을 지워야 하면 [review-response.md](../../../AGENTS/epistemic-rules/pr-workflow/review-response.md) "잘못 단 코멘트의 정정", 지적이나 실패가 이 작업에 드는지는 [stopping-points.md](../../../AGENTS/epistemic-rules/unit-task-workflow/stopping-points.md) "작업 중 드러난 하위 이슈".
