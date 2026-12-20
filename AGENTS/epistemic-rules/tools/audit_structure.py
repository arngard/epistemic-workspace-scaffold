"""폴더 구조, 디스크립터, 파일명 이식성 검사.

공용 인프라는 _audit_core, 오케스트레이션은 audit.py.
"""
import os
import re
import stat
from pathlib import Path

from _audit_core import *  # noqa: F401,F403 - Finding, 상수, 공용 헬퍼
from _bundle_core import file_digest
from _index_core import (
    IndexFormatError, flat_reason, front_matter_description, sequential_tops,
    under_sequential)


def _sequential_leftovers(root: Path, d: Path) -> list[Finding]:
    """순차 분류 하위 폴더에 남은 AGENTS.md, CLAUDE.md마다 경고 1건."""
    out: list[Finding] = []
    for name in (DESCRIPTOR_NAME, "CLAUDE.md"):
        path = d / name
        if path.is_file():
            out.append(Finding(
                WARNING, "descriptor", path.relative_to(root).as_posix(),
                f"순차 분류 하위의 {name} - 분류 최상위가 대신 맡으므로 지운다",
            ))
    return out


def _flat_declared(d: Path) -> bool:
    """디스크립터가 있는 폴더가 INDEX.yaml에 flat을 선언했으면 참."""
    if not (d / DESCRIPTOR_NAME).is_file():
        return False
    try:
        return flat_reason(d) is not None
    except IndexFormatError:
        return False


def check_descriptors(root: Path) -> list[Finding]:
    """모든 폴더가 디스크립터(AGENTS.md)를 갖는지, 폴더 직속 md 수 임계를 검사.

    INDEX.yaml의 "." 항목에 flat(면제 사유)을 선언한 폴더는 임계 경고를 내지
    않는다. 선언은 디스크립터가 있는 폴더에서만 읽고, INDEX.yaml 형식 오류는
    면제 없음으로 본다(형식 오류는 색인 감사가 따로 알린다).

    순차 분류 최상위의 자손 폴더는 디스크립터 의무와 분화 권고에서 뺀다.
    분화의 단위를 최상위의 structure 선언이 정하기 때문이다. 그 폴더에 남은
    AGENTS.md와 CLAUDE.md는 파일마다 경고한다.
    """
    out: list[Finding] = []
    tops = sequential_tops(root, strict=False)
    for d in content_dirs(root):
        if in_norms_dir(root, d):
            continue  # 규범 폴더는 디스크립터를 두지 않는다
        if under_sequential(d, tops):
            out.extend(_sequential_leftovers(root, d))
            continue
        rel = d.relative_to(root) if d != root else Path(".")
        # reference/ 하위 폴더는 immutable raw 보관이라 규약 검사 대상이 아니다.
        # 디스크립터도 강제하지 않고, 분화 권고도 하지 않는다 - 원본을 재편하지
        # 않는 것이 원칙이라 "하위 폴더 분화"는 그 안에서 실행 불가능한 권고다.
        parts = rel.parts
        in_reference_sub = parts and parts[0] == REFERENCE_DIR and len(parts) > 0 and rel != Path(REFERENCE_DIR)
        descriptor = d / DESCRIPTOR_NAME
        if not descriptor.exists() and not in_reference_sub:
            out.append(Finding(VIOLATION, "descriptor", str(rel), "폴더 디스크립터(AGENTS.md) 없음"))
        if in_reference_sub:
            continue
        # 폴더 직속(하위 폴더 제외) md 파일 수. 생성 색인 쪽 파일은 세지 않는다.
        direct_md = [
            p for p in d.iterdir()
            if p.is_file() and p.suffix == ".md" and p.name not in EXEMPT_FILENAMES
            and not is_index_file(p.name) and not is_git_ignored(root, p)
        ]
        if len(direct_md) > FOLDER_MD_LIMIT and not _flat_declared(d):
            out.append(Finding(
                WARNING, "folder-size", str(rel),
                f"폴더 직속 md {len(direct_md)}개 (> {FOLDER_MD_LIMIT}). 하위 폴더 분화 권고",
            ))
    return out


def check_scaffold_state_markers(root: Path) -> list[Finding]:
    """문서 description의 "스캐폴드 상태" 마커와 본문 마커를 대조 (경고).

    front matter의 description에 마커가 있는데 본문에 없으면 경고한다. 인스턴스가
    플레이스홀더 문서를 실제 내용으로 채운 뒤 description을 갱신하지 않으면, 색인이
    그 문서를 아직 비었다고 알려 규범 확인을 건너뛸 근거가 된다. 반대로 본문에서
    마커만 지우고 플레이스홀더를 남긴 경우도 같은 신호로 잡힌다. 어느 쪽이
    낡았는지의 판단은 사람/LLM 몫이다. description 형식 오류는 항목 28 소관이라
    건너뛴다.
    """
    out: list[Finding] = []
    for path in iter_md_files(root):
        if is_index_file(path.name):
            continue
        try:
            desc = front_matter_description(path)
        except IndexFormatError:
            continue
        if not desc or SCAFFOLD_STATE_MARKER not in desc:
            continue
        if SCAFFOLD_STATE_MARKER in body_of(path):
            continue
        out.append(Finding(
            WARNING, "scaffold-state", path.relative_to(root).as_posix(),
            f'description은 "{SCAFFOLD_STATE_MARKER}"라 하는데 본문에 마커가 없음. '
            "채워졌으면 description을 갱신하고, 아직 플레이스홀더면 본문의 마커를 유지한다",
        ))
    return out


def check_empty_folders(root: Path) -> list[Finding]:
    """디스크립터 외 실체가 0건인 폴더 검출 (경고, 골격 폴더 제외).

    삭제 대상 잔재인지, 사양만 있고 실체 0건인 동결인지, 첫 실체 대기 중인
    정상 신설인지는 감사자(LLM)가 판단한다. 생성 색인 쪽 파일과 INDEX.yaml,
    git이 무시하는 항목은 실체로 세지 않는다. reference/<자료 폴더>는 그 폴더
    자신과 아래를 보지 않는다(in_reference_material). 원본 자료의 구조이기 때문이다.
    implementation/<하위 프로젝트> 내부는 content_dirs가 따로 뺀다.
    """
    out: list[Finding] = []
    for d in content_dirs(root):
        rel = d.relative_to(root).as_posix() if d != root else "."
        if rel in SKELETON_DIRS or in_norms_dir(root, d):
            continue
        if in_reference_material(root, d):
            continue
        try:
            entries = [
                e for e in d.iterdir()
                if e.name not in (DESCRIPTOR_NAME, "CLAUDE.md", NORMS_DIR_NAME)
                and not is_index_file(e.name) and not is_git_ignored(root, e)
            ]
        except OSError:
            # 목록 불가 폴더는 정적 감사 대상에서 조용히 건너뛴다.
            continue
        if not entries:
            out.append(Finding(
                WARNING, "empty-folder", rel,
                "디스크립터 외 실체 0건. 잔재 삭제/사양 동결/첫 실체 대기 여부 감사자 판단 필요",
            ))
    return out


def check_name_collision(root: Path) -> list[Finding]:
    """하위 문서 묶음이 아닌 동명 문서-폴더 쌍 검출 (경고).

    `X.md` + `X/`는 하위 문서 묶음 관계의 예약 신호다 (ref:
    workspace-and-project-structure.md "하위 문서 폴더 규칙"). 폴더에
    디스크립터, CLAUDE.md, 색인 파일 외 항목이 없으면 그 관계가 성립할 수
    없으므로 확정 검출한다. 항목이 든 동명 쌍의 실제 관계 판단은 감사자(LLM) 몫이다.
    """
    out: list[Finding] = []
    for d in content_dirs(root):
        parts = d.relative_to(root).parts if d != root else ()
        if parts and parts[0] == REFERENCE_DIR:
            continue  # immutable raw 영역의 이름은 규약 대상이 아니다
        for sub in sorted(d.iterdir()):
            if not sub.is_dir() or is_excluded(root, sub):
                continue
            doc = d / (sub.name + ".md")
            if not doc.exists():
                continue
            has_sub = any(
                p.name not in (DESCRIPTOR_NAME, "CLAUDE.md") and not is_index_file(p.name)
                for p in sub.iterdir()
            )
            if not has_sub:
                out.append(Finding(
                    WARNING, "naming", str(doc.relative_to(root)),
                    f"동명 폴더 {sub.relative_to(root).as_posix()}/에 하위 문서가 없음. "
                    "하위 문서 묶음 관계가 아니면 한쪽을 개명한다",
                ))
    return out


def check_date_prefix_separator(root: Path) -> list[Finding]:
    """날짜 프리픽스 뒤를 하이픈으로 이은 문서, 폴더를 검출한다 (경고).

    규약상 날짜 뒤 제목은 띄어쓰기로 잇는다 (ref: document-temporality.md).
    루트의 reference/ 하위는 원본 파일명을 바꾸지 않으므로 제외한다. 다른 곳에
    있는 같은 이름의 폴더는 제외하지 않는다. implementation/ 하위 프로젝트
    내부도 문서 규약 대상이 아니므로 그 아래에서는 AGENTS/ 하위만 본다.
    """
    out: list[Finding] = []
    for path in walk_paths(root):
        rel_path = path.relative_to(root)
        parts = rel_path.parts
        if parts[0] == REFERENCE_DIR:
            continue
        if len(parts) >= 2 and parts[0] == IMPLEMENTATION_DIR and parts[1] != "AGENTS":
            continue
        if not (path.is_dir() or path.suffix == ".md"):
            continue
        if DATE_HYPHEN_SEPARATOR_RE.match(path.name):
            out.append(Finding(
                WARNING, "date-prefix", str(rel_path),
                "날짜 프리픽스 뒤 구분자가 하이픈 - 띄어쓰기로 잇는다 (yyyy-MM-dd <제목>)",
            ))
    return out


def check_filename_portability(root: Path) -> list[Finding]:
    """윈도우 등 다른 OS에서 clone조차 불가능한 이름을 잡는다.

    추적 파일이면 문서 영역 밖이어도 clone을 막으므로, 점으로 시작하는 폴더도
    EXEMPT_DIRS에 든 것 말고는 본다(walk_paths의 skip_dot=False).
    """
    out: list[Finding] = []
    for path in walk_paths(root, skip_dot=False):
        name = path.name
        rel = str(path.relative_to(root))
        if WINDOWS_FORBIDDEN_RE.search(name):
            out.append(Finding(
                VIOLATION, "portability", rel,
                '윈도우 금지 문자 포함 (< > : " | ? * \\ 또는 제어 문자)',
            ))
        if name != name.rstrip(" ."):
            out.append(Finding(VIOLATION, "portability", rel, "이름 끝의 공백/마침표 (윈도우에서 비정상)"))
        stem = name.split(".", 1)[0].upper()
        if stem in WINDOWS_RESERVED:
            out.append(Finding(VIOLATION, "portability", rel, f"윈도우 예약어 이름 ({stem})"))
    return out


def check_claude_pointers(root: Path) -> list[Finding]:
    """AGENTS.md가 있는 폴더의 CLAUDE.md 포인터 검사 (경고).

    규범 폴더가 아닌 폴더에 AGENTS.md가 있으면 같은 폴더에 내용이 `@AGENTS.md`
    (앞뒤 공백 제외)인 CLAUDE.md가 있어야 한다. 없거나 내용이 다르면 경고한다.
    순차 분류 최상위의 자손 폴더는 건너뛴다(남은 CLAUDE.md는
    check_descriptors가 경고한다). reference/<자료 폴더>는 그 폴더 자신과 아래를
    보지 않는다(in_reference_material). 그 안의 AGENTS.md는 디스크립터가 아니라
    자료의 파일이기 때문이다. implementation/<하위 프로젝트> 내부는 content_dirs가
    따로 뺀다.
    """
    out: list[Finding] = []
    tops = sequential_tops(root, strict=False)
    for d in content_dirs(root):
        if in_norms_dir(root, d) or not (d / DESCRIPTOR_NAME).exists():
            continue
        if in_reference_material(root, d):
            continue
        if under_sequential(d, tops):
            continue
        rel = d.relative_to(root).as_posix() if d != root else "."
        pointer = d / "CLAUDE.md"
        if not pointer.is_file():
            out.append(Finding(
                WARNING, "claude-pointer", rel,
                f"CLAUDE.md 없음. 내용이 {CLAUDE_POINTER}인 CLAUDE.md를 둔다",
            ))
        elif read(pointer).strip() != CLAUDE_POINTER:
            out.append(Finding(
                WARNING, "claude-pointer", rel,
                f"CLAUDE.md 내용이 {CLAUDE_POINTER}가 아님",
            ))
    return out


CLAUDE_SKILLS = (".claude", "skills")
CODEX_SKILLS = (".agents", "skills")
SKILL_FILE = "SKILL.md"

# _lstat_kind의 결과. BLOCKED는 발견을 이미 낸 경로다(링크, 정션, 읽기 실패).
_MISSING, _DIR, _FILE, _OTHER, _BLOCKED = "missing", "dir", "file", "other", "blocked"


def _skill_finding(rel: str, message: str) -> Finding:
    return Finding(VIOLATION, "codex-skill", rel, message)


def _lstat_kind(root: Path, path: Path, out: "list[Finding]") -> str:
    """링크를 따라가지 않고 path의 종류를 가린다. 링크와 읽기 실패는 위반을 더한다."""
    rel = path.relative_to(root).as_posix()
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return _MISSING
    except OSError as e:
        out.append(_skill_finding(rel, f"읽기 실패 ({type(e).__name__})"))
        return _BLOCKED
    if is_link_stat(st):
        out.append(_skill_finding(rel, "심볼릭 링크나 정션. 따라가지 않으므로 실제 폴더나 파일로 둔다"))
        return _BLOCKED
    if stat.S_ISDIR(st.st_mode):
        return _DIR
    if stat.S_ISREG(st.st_mode):
        return _FILE
    return _OTHER


def _walk_dirs(root: Path, parts: "tuple[str, ...]", out: "list[Finding]") -> str:
    """root 아래 parts 경로를 위에서부터 한 단계씩 lstat으로 내려간다.

    모든 단계가 폴더면 _DIR, 어느 단계가 없거나 폴더가 아니면 _MISSING,
    링크나 정션이나 읽기 실패를 만나면 그 단계의 위반을 더하고 _BLOCKED를
    돌려준다. 막힌 단계 아래로는 내려가지 않는다.
    """
    path = root
    for part in parts:
        path = path / part
        kind = _lstat_kind(root, path, out)
        if kind == _BLOCKED:
            return _BLOCKED
        if kind != _DIR:
            return _MISSING
    return _DIR


def _entries(root: Path, d: Path, out: "list[Finding]") -> "list[str]":
    """폴더 d의 엔트리 이름. 나열에 실패하면 위반을 더하고 빈 목록."""
    try:
        return sorted(os.listdir(d))
    except OSError as e:
        out.append(_skill_finding(d.relative_to(root).as_posix(), f"읽기 실패 ({type(e).__name__})"))
        return []


def _skill_digest(root: Path, path: Path, out: "list[Finding]") -> "str | None":
    """SKILL.md의 CRLF 정규화 해시. 없으면 _MISSING. 일반 파일이 아니거나 읽지 못하면 위반을 더하고 None."""
    kind = _lstat_kind(root, path, out)
    if kind == _MISSING:
        return _MISSING  # 목록 조회 뒤 사라진 파일. 호출부가 없음으로 다룬다
    if kind == _BLOCKED:
        return None
    rel = path.relative_to(root).as_posix()
    if kind != _FILE:
        out.append(_skill_finding(rel, f"{SKILL_FILE}이 일반 파일이 아님"))
        return None
    try:
        return file_digest(path)
    except OSError as e:
        out.append(_skill_finding(rel, f"읽기 실패 ({type(e).__name__})"))
        return None


def check_codex_skill_mirror(root: Path) -> list[Finding]:
    """레포 루트 .claude/skills의 SKILL.md마다 .agents/skills에 같은 사본이 있는지 검사 (위반).

    Claude Code는 .claude/skills를, Codex는 .agents/skills를 레포 범위 스킬로
    읽는다. .claude/skills/<이름>/SKILL.md마다 .agents/skills/<이름>/SKILL.md가
    있고 내용(CRLF를 LF로 바꾼 바이트, 묶음 해시와 같은 정규화)이 같아야 한다.
    .agents/skills에만 있는 스킬은 허용한다. .claude/skills가 없으면 볼 것이 없다.
    경로 단계(.claude, .agents, skills, 스킬 폴더, SKILL.md)의 심볼릭 링크와
    윈도우 정션은 따라가지 않고 그 경로의 위반으로 낸다. SKILL.md가 일반 파일이
    아니거나 읽기에 실패해도 감사를 멈추지 않고 그 경로의 위반으로 낸다.
    이름 대조는 디렉토리 엔트리끼리 한다. 대소문자를 무시하는 파일시스템에서도
    이름이 다르면 사본 없음이다.
    """
    out: list[Finding] = []
    if _walk_dirs(root, CLAUDE_SKILLS, out) != _DIR:
        return out
    sources: "list[tuple[str, str]]" = []
    for name in _entries(root, root.joinpath(*CLAUDE_SKILLS), out):
        if _walk_dirs(root, CLAUDE_SKILLS + (name,), out) != _DIR:
            continue
        if SKILL_FILE not in _entries(root, root.joinpath(*CLAUDE_SKILLS, name), out):
            continue
        digest = _skill_digest(root, root.joinpath(*CLAUDE_SKILLS, name, SKILL_FILE), out)
        if digest is not None and digest != _MISSING:
            sources.append((name, digest))
    if not sources:
        return out

    dst_state = _walk_dirs(root, CODEX_SKILLS, out)
    if dst_state == _BLOCKED:
        return out  # .agents나 skills를 따라가지 않으므로 사본을 볼 수 없다
    dst_names = set(_entries(root, root.joinpath(*CODEX_SKILLS), out)) if dst_state == _DIR else set()
    for name, digest in sources:
        rel = "/".join(CODEX_SKILLS + (name, SKILL_FILE))
        source_rel = "/".join(CLAUDE_SKILLS + (name, SKILL_FILE))
        missing = _skill_finding(rel, f"Codex 스킬 사본 없음. {source_rel}과 같은 내용으로 둔다")
        if name not in dst_names:
            out.append(missing)
            continue
        state = _walk_dirs(root, CODEX_SKILLS + (name,), out)
        if state == _BLOCKED:
            continue
        copy = root.joinpath(*CODEX_SKILLS, name, SKILL_FILE)
        if state == _MISSING or SKILL_FILE not in _entries(root, copy.parent, out):
            out.append(missing)
            continue
        copy_digest = _skill_digest(root, copy, out)
        if copy_digest == _MISSING:
            out.append(missing)
        elif copy_digest is not None and copy_digest != digest:
            out.append(_skill_finding(rel, f"내용이 {source_rel}과 다름"))
    return out


def check_norms_dir_descriptors(root: Path) -> list[Finding]:
    """규범 폴더 안의 AGENTS.md, CLAUDE.md 검사 (위반).

    규범 폴더(AGENTS/와 그 아래)는 폴더 디스크립터와 CLAUDE.md 포인터를 두지 않는다.
    규범 폴더 안의 AGENTS.md는 규범 문서가 아니라 디스크립터로 읽히고, CLAUDE.md는
    그 폴더의 파일을 다룰 때 도구가 불러들인다. 파일마다 위반 1건을 낸다.
    """
    out: list[Finding] = []
    for d in content_dirs(root):
        if not in_norms_dir(root, d):
            continue
        for name in (DESCRIPTOR_NAME, "CLAUDE.md"):
            path = d / name
            if path.is_file():
                out.append(Finding(
                    VIOLATION, "norms-descriptor", path.relative_to(root).as_posix(),
                    f"규범 폴더 안의 {name}. 규범 폴더는 디스크립터와 CLAUDE.md를 두지 않는다",
                ))
    return out


EPISTEMIC_DIR = "epistemic-structure"
# 이름이 날짜인 폴더: 연(yyyy), 연월(yyyy-MM), 연월일(yyyy-MM-dd).
# 순차 분류 선언이 없어도 이름이 구성을 설명하므로 부모 문서 검사에서 뺀다.
DATE_FOLDER_RE = re.compile(r"\d{4}(-\d{2}(-\d{2})?)?")


def check_parent_documents(root: Path) -> list[Finding]:
    """부모 문서 없는 분류 폴더 검출 (경고).

    `epistemic-structure/` 아래 폴더 X/(규범 폴더 제외)가 디스크립터를 갖는데
    같은 층에 같은 이름의 부모 문서 X.md가 없으면 경고한다. 분류용 하위 폴더도
    부모 문서를 둔다 (ref: workspace-and-project-structure.md "하위 문서 폴더
    규칙"). 순차 분류 최상위와 그 자손, 이름이 날짜인 폴더, ontology/ 직속의 네
    구성 요소 밖 폴더(check_ontology_documents가 옮기라고 낸다)는 예외다. 디스크립터가
    없는 폴더는 check_descriptors가 위반으로 내므로 여기서는 보지 않는다.
    """
    out: list[Finding] = []
    tops = sequential_tops(root, strict=False)
    for d in content_dirs(root):
        if d == root:
            continue
        parts = d.relative_to(root).parts
        if len(parts) < 2 or parts[0] != EPISTEMIC_DIR:
            continue
        if in_norms_dir(root, d) or not (d / DESCRIPTOR_NAME).is_file():
            continue
        if d in tops or under_sequential(d, tops):
            continue
        if DATE_FOLDER_RE.fullmatch(d.name):
            continue
        if d.parent == root / ONTOLOGY_DIR and d.name not in ONTOLOGY_SECTIONS:
            continue  # 온톨로지 검사(항목 34)가 구성 요소 밖 폴더로 내므로 부모 문서를 권하지 않는다
        if (d.parent / (d.name + ".md")).is_file():
            continue
        out.append(Finding(
            WARNING, "parent-doc", d.relative_to(root).as_posix(),
            f"부모 문서 {d.name}.md 없음. 분류 폴더는 같은 층에 같은 이름의 "
            "부모 문서를 둔다 (순차 분류 예외)",
        ))
    return out
