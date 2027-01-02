#!/usr/bin/env python3
"""에피스테믹 워크스페이스 기계 감사 - 공용 인프라.

Finding 데이터클래스, 상수, 공용 헬퍼(순회/읽기/링크 해석 등)를 담는다.
검사 함수는 audit_*.py 의미 모듈에, 오케스트레이션과 진입점은 audit.py에 있다.
"""

import os
import re
import stat
import subprocess
import sys
import unicodedata
import urllib.parse
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

# 증거 폴더와 그 아래 외부 증거(자료 폴더), 내부 증거 (ref: evidence/AGENTS/epistemic-rules.md).
EVIDENCE_DIR = "evidence"
REFERENCE_DIR = "evidence/reference"
EXPERIMENTS_DIR = "evidence/experiments"
IMPLEMENTATION_DIR = "implementation"
WORKLOG_DIR = "worklog"
# 도구 전용 파일은 front matter 면제 (ref: writing-style.md "도구 전용 설정 파일 예외"). SKILL.md는 자체 규격(name, description).
# 아래 두 목록, 점으로 시작하는 이름의 제외(is_exempt_name), git 무시 경로의 처리
# (git_ignored_paths)를 바꾸면 writing-style.md "도구 전용 설정 파일 예외"의 도구
# 전용 파일과 대상 밖 목록도 함께 고친다.
EXEMPT_FILENAMES = {"CLAUDE.md", "copilot-instructions.md", "SKILL.md"}
# 순회에서 빼는 폴더 이름. 점으로 시작하는 이름은 이 목록과 별개로 모두 빠진다.
EXEMPT_DIRS = {".git", ".claude", ".agents", ".github", ".kiro", "node_modules", ".tmp", "__pycache__"}
# 윈도우 정션의 재분석 태그. stat 모듈은 이 상수를 윈도우에서만 두므로 값을 함께 둔다.
IO_REPARSE_TAG_MOUNT_POINT = getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003)

# 폴더 디스크립터 파일명. 예외로 정한 폴더를 뺀 모든 폴더가 이 파일을 가진다 (folder-structure.md
# "폴더 구조와 디스크립터"). 같은 폴더의 CLAUDE.md가 @AGENTS.md로 가져온다.
DESCRIPTOR_NAME = "AGENTS.md"

# 아직 실제 내용으로 채워지지 않은 스캐폴드 출고 상태를 알리는 마커. 문서
# front matter의 description과 본문 양쪽에 같은 문구가 있어야 정합이다.
SCAFFOLD_STATE_MARKER = "스캐폴드 상태"

# 규범 폴더 이름과 상류 규범 묶음 이름. 규범 폴더는 어느 깊이에서든 이름이
# AGENTS인 폴더와 그 아래 전부이며, 폴더 디스크립터와 CLAUDE.md 포인터를 두지 않는다.
NORMS_DIR_NAME = "AGENTS"
BUNDLE_NAME = "epistemic-rules"
# 폴더 색인 파일 이름. 쪽이 둘 이상이면 INDEX2.md, INDEX3.md 순이다.
# INDEX.yaml은 색인이 읽는 설명 원본이다.
INDEX_NAME = "INDEX.md"
INDEX_YAML_NAME = "INDEX.yaml"
INDEX_PAGE_RE = re.compile(r"^INDEX(?:[2-9]|[1-9]\d+)?\.md$")


# 자료 폴더 안의 진척 기록 폴더 등재. evidence/reference/AGENTS.md에 인라인 코드로 적은
# evidence/reference/<자료 폴더>/AGENTS/ 경로(끝 슬래시 포함)가 등재다 (ref:
# evidence/reference/AGENTS/epistemic-rules/reference-folder.md "처리 여부 식별").
PROGRESS_SPAN_RE = re.compile(r"`(evidence/reference/(?:[^`/\s]+/)+AGENTS/)`")


def is_index_file(name: str) -> bool:
    """색인 쪽 파일(INDEX.md, INDEX2.md ...)이나 INDEX.yaml이면 참."""
    return bool(INDEX_PAGE_RE.match(name)) or name == INDEX_YAML_NAME


# 폴더 CLAUDE.md의 표준 내용 - 같은 폴더의 AGENTS.md를 가져온다.
CLAUDE_POINTER = "@AGENTS.md"
# 가져오기 줄: 줄 전체가 공백 없는 @경로. 문장 속 @경로는 가져오기 검사 대상이 아니다.
# @[이름](경로) 줄은 다른 도구의 가져오기 형식이라 제외한다. 경로는 링크 검사가 본다.
IMPORT_LINE_RE = re.compile(r"^@(?!\[)(\S+)$")

# 온톨로지의 네 구성 요소 폴더와 그 개념 문서에 늘 두는 절 (ref:
# epistemic-structure/ontology/<구성 요소>/AGENTS/epistemic-rules.md "절 구성").
ONTOLOGY_DIR = "epistemic-structure/ontology"
ONTOLOGY_SECTIONS = {
    "entity": ("정의", "근거 자료"),
    "relation": ("관계", "근거 자료"),
    "abstract": ("공통 성질", "하위 분류", "묶는 이유", "근거 자료"),
    "function": ("주체", "내용", "조건과 결과", "근거 자료"),
}

# 에피스테믹 골격이 출고하는 표준 폴더. 실체 0건 검출에서 상시 예외.
SKELETON_DIRS = {
    ".", "AGENTS", "AGENTS/epistemic-rules/tools", "epistemic-structure",
    "epistemic-structure/ontology", "epistemic-structure/knowledge",
    "epistemic-structure/direction", "epistemic-structure/strategy",
    "epistemic-structure/specification",
    WORKLOG_DIR, EVIDENCE_DIR, REFERENCE_DIR, EXPERIMENTS_DIR, IMPLEMENTATION_DIR,
} | {f"{ONTOLOGY_DIR}/{c}" for c in ONTOLOGY_SECTIONS}

# --- 임계값 ---
# 상류가 보수적 초기값으로 두고 운영하며 조정한다. 상속한 저장소는 이 상수를
# 고치지 않는다(묶음 동일성 검사, 항목 30). 다른 값이 필요하면 경고를
# 의식적으로 수용하거나 상류에 변경을 제안한다.
# 공백 제외 문자 수. "한글 기준" 근사.
SIZE_LIMIT_NODE = 5000        # 지식/전략 노드 등 일반 현재적 문서
SIZE_LIMIT_TEMPORAL = 10000   # 히스토리 문서(is_history_document)는 누적이 본질
# 진입층(루트 AGENTS.md)과 폴더 디스크립터(AGENTS.md)는 구조적으로 길어진다 -
# 진입층은 요지 가져오기/정체성/고유 규범과 덮어쓰기 목록을 한 파일에 담고,
# 디스크립터는 폴더의 규칙과 하위 구성을 한 파일에 담는다. 루트 요지
# AGENTS/epistemic-rules.md는 일반 임계를 따르고, 상황별 트리거 목록은 요지가
# 가리키는 AGENTS/epistemic-rules/when-to-read.md에 둔다 (ref: document-units.md "분량 보조 지표").
SIZE_LIMIT_DESCRIPTOR = 5000  # 진입층/폴더 디스크립터(AGENTS.md) 완화 임계
FOLDER_MD_LIMIT = 25          # 폴더 직속 md 파일 수 - 초과 시 분화 권고
TEMPORAL_MIX_REPEAT = 5       # 현재적 문서 내 날짜 패턴 반복 임계
# 정규식 스캔 대상 파일 읽기 상한(문자 수). DOTALL 정규식이 초대형 입력에서
# 과도한 백트래킹/메모리를 쓰지 않도록 상한을 둔다. 규약 문서는 이 값을 한참
# 밑돌며(분량 임계 5000자), 초과분은 어차피 분량 위반이라 잘려도 무해하다.
MAX_READ_CHARS = 1_000_000

FRONT_MATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
# 표시텍스트와 대상을 함께 캡처 - 표시텍스트 정합 검사용.
LINK_TEXT_RE = re.compile(r"\[([^\]]*)\]\(([^)\s]+)\)")
# 로컬 .md 링크 바로 뒤에 인용된 섹션명 - 섹션 참조 검사용.
# 관례는 URL 앵커(#) 대신 링크 뒤 인용 섹션명이나, 앵커 표기도 관대히 받는다.
SECTION_REF_RE = re.compile(r'\]\(([^)\s]+\.md(?:#[^)\s]*)?)\)\s*"([^"\n]+)"')
# 헤딩 추출과 번호 접두(N. ) 정규화 - 참조는 접두를 생략하는 관례라 대조 전 제거.
# 닫는 해시(## 제목 ##)는 제목에서 뗀다. 앞에 공백이 없는 #(C#)는 제목의 일부다.
HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)(?:\s+#+)?\s*$", re.MULTILINE)
ENUM_PREFIX_RE = re.compile(r"^\d+\.\s+")
# URL 스킴은 2글자 이상으로 판별 - 윈도우 드라이브 문자(C: 등) 오인 방지
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]+:")
WINDOWS_FORBIDDEN_RE = re.compile(r'[<>:"|?*\\\x00-\x1f]')
WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {
    f"LPT{i}" for i in range(1, 10)
}


def field_key_pattern(field: str) -> str:
    """front matter 줄 머리의 매핑 키 field를 찾는 정규식 문자열(re.MULTILINE으로 쓴다).

    YAML처럼 콜론 뒤에 공백이나 줄 끝이 와야 키다. tags:[a]나
    date created:2026-01-01은 YAML이 키가 아닌 한 덩어리 값으로 읽으므로
    키로 보지 않는다. 필수 필드 검사와 태그 파서가 같은 규칙을 쓴다.
    """
    return rf"^{re.escape(field)}[ \t]*:(?=[ \t\r]|$)"


# front matter 날짜 필드 값 형식 (yyyy-MM-dd). 필드 존재만 보면 잘못된 값이
# 통과하므로 값도 검사한다.
DATE_VALUE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# 지향 범주(목적, 원칙, 추구)와 전략 범주(대응안: 진단과 방안).
DIRECTION_DIR = "epistemic-structure/direction"
STRATEGY_DIR = "epistemic-structure/strategy"
# 전략 문서(strategy/ 직속)의 추가 필수 속성 (ref: strategy/AGENTS/epistemic-rules.md
# "Front matter 속성"). 하위 폴더 문서와 디스크립터에는 강제하지 않고, 지향 문서에는 두지 않는다.
STRATEGY_FIELDS = ("importance", "urgency")
# 날짜 프리픽스: 파일이나 폴더 이름이 yyyy-MM-dd로 시작한다. 문서의 판정은 is_history_document.
# 시각 확장(yyyy-MM-ddTHH-mm)도 인정한다 (ref: document-temporality.md).
# 규약상 구분자는 띄어쓰기이나, 하이픈 구분자도 프리픽스로 인정해 기존
# 문서가 히스토리 문서로 판정되게 한다. 하이픈 구분자는 별도로 경고한다.
DATE_PREFIX_RE = re.compile(r"^\d{4}-\d{2}-\d{2}([-.T ]|$)")
DATE_HYPHEN_SEPARATOR_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}-\d{2})?-")
# 본문 내 날짜 헤더/불릿 반복 검출 (시간성 혼합 신호).
DATE_LINE_RE = re.compile(r"^\s*(?:[-*#>]+\s*)*\d{4}-\d{2}-\d{2}\b", re.MULTILINE)
# TASK_TREE 속성 노드 표준 키. 이 키로 시작하는 불릿만 표준으로 인정.
TASK_TREE_ATTR_KEYS = ("설명", "상태 상세", "외부 참조", "브랜치")
# STATUS 레지스트리 표의 시각 표기와 표준 헤더. 미수행 placeholder는 허용.
# 시각은 KST 기준이며 존 표기는 생략하는 것이 관례다. 관례를 어기고 " KST"를
# 덧붙인 자식 기재도 깨지지 않게 접미를 선택적으로 허용한다.
STATUS_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}( KST)?$")
STATUS_HEADER_CELLS = ["이름", "마지막 수행"]
STATUS_PLACEHOLDER = {"(아직 없음)", "-"}
# 비ASCII 문장 부호 검출 대상과 ASCII 대체 힌트 (ref: writing-style/ascii-punctuation.md).
# 코드 펜스, 인라인 코드는 검사 전 제거하므로 코드와 고정폭 box-drawing 트리는
# 검출에서 빠진다. 백틱으로 감싼 부호 원형도 빠지므로, 부호를 가리키는 표기를
# 이름과 코드포인트로 쓰는 일은 규칙이 맡는다.
NON_ASCII_PUNCT = {
    "—": "em dash - 부연은 ' - ', 정의는 ': ', 분리는 '. '",
    "→": "화살표 - 흐름/상태 변화는 '->'",
    "←": "화살표 - 흐름/상태 변화는 '<-'",
    "·": "가운뎃점 - 나열은 ', ', 양자택일은 '/'",
    "…": "말줄임표 - '...' 또는 '등'",
    "“": "둥근 여는 큰따옴표 - ASCII 큰따옴표 사용",
    "”": "둥근 닫는 큰따옴표 - ASCII 큰따옴표 사용",
    "‘": "둥근 여는 작은따옴표 - ASCII 작은따옴표 사용",
    "’": "둥근 닫는 작은따옴표 - ASCII 작은따옴표 사용",
}

VIOLATION = "violation"
WARNING = "warning"


@dataclass(frozen=True)
class Finding:
    """감사 발견 1건. 서식 문자열 대신 구조화된 데이터로 다룬다.

    severity는 VIOLATION 또는 WARNING. category는 검사 종류 태그
    (front-matter, link, size 등). path는 워크스페이스 루트 상대 경로 표기로,
    운영체제와 무관하게 슬래시로 고정한다.
    출력 서식은 format()이 한 곳에서 결정한다.
    """

    severity: str
    category: str
    path: str
    message: str

    def __post_init__(self) -> None:
        if os.sep != "/":
            object.__setattr__(self, "path", self.path.replace(os.sep, "/"))

    def format(self) -> str:
        body = f"[{self.category}] {self.path}: {self.message}"
        prefix = "VIOLATION" if self.severity == VIOLATION else "WARNING  "
        return f"{prefix} {body}"


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def text_size(text: str) -> int:
    """분량 검사의 분량. 공백 문자를 뺀 글자 수다.

    감사 분량 검사와 색인 쪽 나누기가 같은 함수를 써서 둘이 어긋나지 않는다.
    """
    return len(re.sub(r"\s", "", text))


def is_exempt_name(name: str) -> bool:
    """순회에서 빼는 이름이면 참: 점으로 시작하는 이름과 EXEMPT_DIRS 이름.

    색인 항목(_index_core)과 상류 묶음의 파일 목록(_bundle_core)도 점으로 시작하는
    이름을 빼므로, 감사도 같은 규칙을 써서 셋의 범위가 어긋나지 않게 한다.
    추적하지 않는 편집기 폴더(.vscode 등) 하나로 감사 위반이 생기지 않는다.
    """
    return name.startswith(".") or name in EXEMPT_DIRS


def is_link_stat(st: os.stat_result) -> bool:
    """lstat 결과가 심볼릭 링크나 윈도우 정션(마운트 지점 재분석 지점)이면 참."""
    if stat.S_ISLNK(st.st_mode):
        return True
    if getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
        tag = getattr(st, "st_reparse_tag", None)
        return tag is None or tag == IO_REPARSE_TAG_MOUNT_POINT
    return False


def is_link(path: Path) -> bool:
    """path가 심볼릭 링크나 윈도우 정션이면 참. lstat에 실패하면 거짓.

    Python 3.12 미만의 os.walk와 is_symlink()는 정션을 링크로 보지 않으므로
    lstat의 재분석 태그로 가린다.
    """
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return is_link_stat(st)


_nested_repo_cache: "dict[tuple[Path, bool], tuple[Path, ...]]" = {}


def nested_repo_dirs(root: Path, skip_dot: bool = True) -> tuple[Path, ...]:
    """루트 아래 중첩 git 레포(서브모듈, 내장 클론)의 최상위 폴더들.

    자체 .git(폴더 또는 파일)을 가진 폴더는 독립 워크스페이스이며 자기
    규약으로 별도 감사한다. 스캐폴드를 서브모듈로 품는 배치에서 감사가
    서브모듈 내부까지 이중 스캔하는 것을 막는다.

    os.walk로 순회하며 순회에서 빼는 이름과 심볼릭 링크, 정션을 가지치기하고
    중첩 레포를 발견하면 그 내부로 더 내려가지 않는다. 링크를 따르지 않아
    루트 밖 탈출과 순환을 막는다. 빼는 이름은 순회(walk_paths)와 같은
    skip_dot 정책을 따른다(참이면 is_exempt_name, 거짓이면 EXEMPT_DIRS만).
    점 폴더 아래로 내려가는 순회도 그 안의 중첩 레포를 알아야 하기 때문이다.
    결과는 루트와 정책별로 캐시한다.
    """
    key = (root, skip_dot)
    if key not in _nested_repo_cache:
        exempt = is_exempt_name if skip_dot else EXEMPT_DIRS.__contains__
        found: list[Path] = []
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            d = Path(dirpath)
            has_git = ".git" in dirnames or ".git" in filenames
            dirnames[:] = sorted(
                n for n in dirnames if not exempt(n) and not is_link(d / n))
            if d != root and has_git:
                found.append(d)
                dirnames[:] = []  # 중첩 레포 내부는 더 순회하지 않는다
        _nested_repo_cache[key] = tuple(sorted(found))
    return _nested_repo_cache[key]


_ignored_cache: "dict[Path, frozenset[str]]" = {}

# 감사 한 번(run_audit)의 실행 동안만 켜는 기억. 감사는 실행 중에 파일을 바꾸지 않으므로
# 순회 결과와 링크 대상 판정의 폴더 목록을 다시 읽지 않는다. 꺼져 있으면 매번 디스크를 읽는다.
_run_cache: "dict | None" = None


@contextmanager
def run_cache():
    """with 블록 안에서 walk_paths의 결과와 locate_target의 폴더 목록을 기억한다."""
    global _run_cache
    outer = _run_cache
    if outer is None:
        _run_cache = {}
    try:
        yield
    finally:
        _run_cache = outer


def _folder_entries(folder: Path) -> "dict[str, Path] | None":
    """폴더의 항목 이름 -> 경로. 목록을 읽지 못하면 None."""
    key = ("entries", str(folder))
    if _run_cache is not None and key in _run_cache:
        return _run_cache[key]
    try:
        entries = {entry.name: entry for entry in folder.iterdir()}
    except OSError:
        entries = None
    if _run_cache is not None:
        _run_cache[key] = entries
    return entries


def _git_out(root: Path, args: "list[str]") -> "bytes | None":
    """git 명령의 표준 출력. git이 없거나 실패하면 None."""
    try:
        r = subprocess.run(["git", *args], cwd=str(root),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError:
        return None
    return r.stdout if r.returncode == 0 else None


def git_ignored_paths(root: Path) -> "frozenset[str]":
    """git이 무시하는 미추적 경로(루트 상대 POSIX, NFC, 끝 / 없음).

    루트가 git 작업 트리의 최상위일 때만 읽는다. git이 없거나, 루트가 작업
    트리 밖이거나 최상위가 아니면(바깥 저장소의 하위 폴더, 무시 폴더 안에 둔
    사본 등) 빈 집합이라 파일시스템 순회를 그대로 쓴다. 통째로 무시되는
    폴더는 폴더 하나로 든다. 추적 파일은 무시 패턴에 맞아도 들지 않는다.
    core.precomposeunicode가 켜진 git은 이름을 NFC로 내므로 디스크 이름과
    견줄 때 양쪽을 NFC로 맞춘다.
    """
    if root not in _ignored_cache:
        found: "frozenset[str]" = frozenset()
        top = _git_out(root, ["rev-parse", "--show-toplevel"])
        if top is not None:
            top_dir = top.decode("utf-8", "surrogateescape").strip()
            if nfc(os.path.realpath(top_dir)) == nfc(os.path.realpath(str(root))):
                out = _git_out(root, ["ls-files", "--others", "--ignored",
                                      "--exclude-standard", "--directory", "-z"])
                if out is not None:
                    found = frozenset(
                        nfc(s.decode("utf-8", "surrogateescape")).rstrip("/")
                        for s in out.split(b"\0") if s)
        _ignored_cache[root] = found
    return _ignored_cache[root]


def is_git_ignored(root: Path, path: Path) -> bool:
    """path나 그 상위 폴더가 git이 무시하는 미추적 경로면 참 (git_ignored_paths)."""
    ignored = git_ignored_paths(root)
    if not ignored:
        return False
    rel = nfc(path.relative_to(root).as_posix())
    if rel in ignored:
        return True
    i = rel.find("/")
    while i != -1:
        if rel[:i] in ignored:
            return True
        i = rel.find("/", i + 1)
    return False


def in_nested_repo(root: Path, path: Path, skip_dot: bool = True) -> bool:
    return any(
        path == repo or repo in path.parents
        for repo in nested_repo_dirs(root, skip_dot)
    )


def is_excluded(root: Path, path: Path, skip_dot: bool = True) -> bool:
    """순회 공통 제외 판정 (walk_paths와 그 위의 순회, 묶음의 파일 목록 공유).

    루트 상대 경로 성분에 순회에서 빼는 이름(is_exempt_name: 점으로 시작하는
    이름과 EXEMPT_DIRS)이 있는 경로, 중첩 git 레포 하위, 심볼릭 링크와 정션,
    git이 무시하는 미추적 경로(is_git_ignored)는 제외한다. skip_dot이 거짓이면
    점으로 시작하는 이름은 EXEMPT_DIRS에 든 것만 뺀다. 링크 판정은 path
    자신만 보므로 링크 아래로 내려가지 않는 일은 순회(walk_paths)가 맡는다.
    카테고리별 추가 규칙(reference, implementation)은 각 호출부가 자기 책임으로
    덧붙인다.
    """
    parts = path.relative_to(root).parts
    exempt = is_exempt_name if skip_dot else EXEMPT_DIRS.__contains__
    if any(exempt(part) for part in parts):
        return True
    if in_nested_repo(root, path, skip_dot):
        return True
    if is_link(path):  # 링크와 정션은 순회 대상에서 뺀다 (루트 밖 탈출/순환 방지)
        return True
    if is_git_ignored(root, path):
        return True
    return False


def registered_progress_dirs(root: Path) -> "tuple[str, ...]":
    """evidence/reference/AGENTS.md가 등재한 진척 기록 폴더(루트 상대 POSIX, 끝 /, NFC).

    front matter, 코드 펜스, HTML 주석 밖의 인라인 코드 가운데 경로 전체가
    evidence/reference/<자료 폴더>/AGENTS/ 꼴인 것을 모은다. 자료 폴더 경로의 성분에
    AGENTS가 있으면(규범 폴더 evidence/reference/AGENTS/ 아래) 등재가 아니다.
    정렬하고 중복을 뺀다. 디스크립터가 없으면 빈 튜플이다.
    """
    path = root / REFERENCE_DIR / DESCRIPTOR_NAME
    if not path.is_file():
        return ()
    text = body_of(path)
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    found = set()
    for span in PROGRESS_SPAN_RE.findall(nfc(text)):
        middle = span.split("/")[2:-2]
        if NORMS_DIR_NAME in middle:
            continue
        found.add(span)
    return tuple(sorted(found))


def in_progress_dir(rel_posix: str, registered: "tuple[str, ...]") -> bool:
    """루트 상대 POSIX 경로가 등재한 진척 기록 폴더 안이면 참."""
    rel = nfc(rel_posix)
    return any(rel.startswith(d) for d in registered)


def walk_paths(root: Path, skip_dot: bool = True) -> "list[Path]":
    """root 아래에서 제외(is_excluded)되지 않은 폴더와 파일의 경로(정렬, root 자신 제외).

    os.walk로 위에서부터 내려가며 제외된 폴더(점으로 시작하는 폴더와 도구 전용
    폴더, 중첩 레포, 심볼릭 링크와 정션, git 무시 폴더)를 내려가기 전에
    가지친다. 그 아래 항목은 열거하지 않는다. skip_dot은 is_excluded에 넘긴다.
    """
    key = ("walk", str(root), skip_dot)
    if _run_cache is not None and key in _run_cache:
        return list(_run_cache[key])
    found: "list[Path]" = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        d = Path(dirpath)
        keep = []
        for name in dirnames:
            path = d / name
            if is_excluded(root, path, skip_dot):
                continue
            keep.append(name)
            found.append(path)
        dirnames[:] = keep
        found.extend(d / name for name in filenames
                     if not is_excluded(root, d / name, skip_dot))
    found.sort()
    if _run_cache is not None:
        _run_cache[key] = tuple(found)
    return found


def iter_md_files(root: Path):
    """규약 검사 대상 .md 순회.

    evidence/reference/ 내부는 immutable raw 자료라 규약 검사 대상이 아니다
    (디스크립터 AGENTS.md 자체와 규범 폴더 evidence/reference/AGENTS/만 예외).
    implementation/ 하위 프로젝트 내부(소스 트리)도 대상이 아니다 -
    소스 폴더 구조는 코드 생태계 관례가 지배한다 (ref: folder-structure.md
    "폴더 구조와 디스크립터" implementation 예외). 직할 AGENTS.md와
    그 하위 문서 폴더 AGENTS/만 검사한다.
    evidence/reference/와 implementation/ 직속의 생성 색인 쪽 파일(INDEX.md, INDEX2.md
    ...)은 감사 대상이다. 그 하위 폴더의 색인 쪽 파일은 대상이 아니다.
    evidence/reference/AGENTS.md가 등재한 진척 기록 폴더(registered_progress_dirs) 안의
    문서는 자료가 아니라 운영 파일이라 감사 대상이다.
    순회와 제외는 walk_paths가 담당한다. 이름이 .md로 끝나는(대소문자 구분)
    일반 파일만 낸다.
    """
    progress = registered_progress_dirs(root)
    for path in walk_paths(root):
        if not (path.name.endswith(".md") and path.is_file()):
            continue
        parts = path.relative_to(root).parts
        operation = "/".join(parts[:-1]) in (REFERENCE_DIR, IMPLEMENTATION_DIR) and (
            parts[-1] == DESCRIPTOR_NAME or INDEX_PAGE_RE.match(parts[-1]))
        if (in_material_content(root, path) and not operation
                and not in_progress_dir("/".join(parts), progress)):
            continue
        yield path


def reference_rest(rel: str) -> "tuple[str, ...] | None":
    """루트 상대 POSIX 경로에서 자료 폴더(REFERENCE_DIR) 아래의 성분. 자료 폴더 자신이면 (), 밖이면 None."""
    head = tuple(REFERENCE_DIR.split("/"))
    parts = tuple(rel.split("/"))
    return parts[len(head):] if parts[:len(head)] == head else None


def in_reference_material(root: Path, path: Path) -> bool:
    """path가 evidence/reference/<자료 폴더>와 그 아래(규범 폴더 evidence/reference/AGENTS/ 밖)인지 판정한다.

    들여온 원본 자료의 구조라 규약 검사 대상이 아니다. evidence/reference/ 자신은
    거짓이고, 그 직속 파일(디스크립터와 색인 쪽 포함)은 참이다. 그런 예외는
    호출부가 정한다.
    """
    rest = reference_rest(path.relative_to(root).as_posix())
    return bool(rest) and rest[0] != NORMS_DIR_NAME


def in_implementation_project(root: Path, path: Path) -> bool:
    """path가 implementation/<하위 프로젝트>와 그 아래(규범 폴더 implementation/AGENTS/ 밖)인지 판정한다.

    하위 프로젝트의 소스 트리는 코드 생태계 관례가 지배한다 (ref:
    folder-structure.md "폴더 구조와 디스크립터" implementation 예외).
    implementation/ 자신은 거짓이고, 그 직속 파일은 참이다.
    """
    parts = path.relative_to(root).parts
    return len(parts) >= 2 and parts[0] == IMPLEMENTATION_DIR and parts[1] != NORMS_DIR_NAME


def in_material_content(root: Path, path: Path) -> bool:
    """path가 reference 자료나 구현 하위 프로젝트 안인지 판정한다.

    감사 순회(iter_md_files)와 묶음 파일 목록(_bundle_core.bundle_files)이
    쓴다. 자료로 들여온 사본이나 하위 프로젝트의 문서를 규약 문서나 상류
    묶음으로 오인하지 않으려는 것이다. 실체 0건 폴더 검사와 CLAUDE.md 포인터
    검사는 reference 쪽만 이 판정으로 빼고(in_reference_material), 구현 쪽은
    순회 대상(content_dirs)에서 따로 빠진다.
    """
    return in_reference_material(root, path) or in_implementation_project(root, path)


def in_norms_dir(root: Path, d: Path) -> bool:
    """폴더 d가 규범 폴더(루트 상대 경로 성분에 AGENTS가 있는 폴더)인지 판정.

    파일은 path.parent로 부른다. 루트 자신은 규범 폴더가 아니다.
    """
    return NORMS_DIR_NAME in d.relative_to(root).parts


def _has_bundle_pair(parts: "tuple[str, ...]") -> bool:
    """경로 성분에 AGENTS 바로 다음 epistemic-rules가 있으면 참."""
    return any(
        a == NORMS_DIR_NAME and b == BUNDLE_NAME for a, b in zip(parts, parts[1:])
    )


def in_bundle_detail(root: Path, d: Path) -> bool:
    """폴더 d가 묶음 세부 폴더(AGENTS 바로 다음 성분이 epistemic-rules)인지 판정."""
    return _has_bundle_pair(d.relative_to(root).parts)


def is_bundle_path(root: Path, path: Path) -> bool:
    """path가 상류 규범 묶음 경로인지 판정한다.

    루트 상대 경로 성분에 AGENTS 바로 다음 epistemic-rules가 있거나, 이름이
    epistemic-rules.md이고 부모 폴더 이름이 AGENTS이면 참이다(묶음 요지 파일).
    경로 모양만 보며 파일 실재나 순회 제외는 보지 않는다.
    """
    parts = path.relative_to(root).parts
    if _has_bundle_pair(parts):
        return True
    return (
        len(parts) >= 2 and parts[-1] == BUNDLE_NAME + ".md"
        and parts[-2] == NORMS_DIR_NAME
    )


def imports_in(path: Path) -> "list[tuple[int, str]]":
    """front matter와 코드 펜스 밖의 가져오기 줄 (줄 번호, 경로) 목록.

    가져오기 줄은 줄 전체가 @경로인 줄이다. 줄 번호는 파일 전체 기준 1부터다.
    """
    text = read(path)
    match = FRONT_MATTER_RE.match(text)
    offset = text[:match.end()].count("\n") if match else 0
    out: "list[tuple[int, str]]" = []
    in_fence = False
    for i, line in enumerate(text[match.end():].splitlines() if match else text.splitlines()):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = IMPORT_LINE_RE.match(stripped)
        if m:
            out.append((offset + i + 1, m.group(1)))
    return out


def read(path: Path) -> str:
    # 인코딩을 UTF-8로 고정 - 윈도우의 로케일 기본 인코딩(cp949)에 의존하지 않는다.
    # 정규식 스캔의 백트래킹/메모리 노출을 막기 위해 상한까지만 읽는다.
    with path.open("r", encoding="utf-8", errors="replace") as f:
        return f.read(MAX_READ_CHARS)


def is_history_document(root: Path, path: Path) -> bool:
    """히스토리 문서인지 루트 상대 경로로 판정한다 (ref: document-temporality.md "표준 문서 유형의 시간성").

    이름이나 상위 폴더 이름에 날짜 프리픽스가 있으면 참이다. 날짜 폴더 아래라도 폴더
    디스크립터, 색인, 규범 폴더의 문서는 현재적 문서다.
    """
    *folders, name = path.relative_to(root).parts
    if DATE_PREFIX_RE.match(name):
        return True
    if name == DESCRIPTOR_NAME or is_index_file(name) or NORMS_DIR_NAME in folders:
        return False
    return any(DATE_PREFIX_RE.match(folder) for folder in folders)


def body_of(path: Path) -> str:
    return FRONT_MATTER_RE.sub("", read(path))


def links_in(path: Path) -> list[str]:
    text = FRONT_MATTER_RE.sub("", read(path))
    # 예시 링크 오탐 방지: 펜스 코드 블록, 인라인 코드, HTML 주석은 제외
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    text = re.sub(r"`[^`\n]*`", "", text)
    return LINK_RE.findall(text)


def join_raw(source: Path, target: str) -> str:
    """source 문서 위치 기준으로 target(퍼센트 인코딩 해제)을 이은 경로. .. 을 접지 않는다.

    실재 확인에 쓴다. 링크 폴더 뒤의 .. 은 OS가 링크를 따라간 뒤에 풀어야
    실제 대상과 같다. 윈도우는 .. 을 링크를 따르기 전에 문자열로 풀므로 접은 경로를
    쓴다. 접지 않으면 긴 폴더 아래에서 경로 길이 제한(MAX_PATH)에 걸려 있는 대상도
    없다고 나온다. 끝 구분자와 NUL은 접으면 사라지므로 남겨 파일로 열리지 않게 한다.
    """
    raw = os.path.join(str(source.parent), urllib.parse.unquote(target))
    if os.name != "nt" or "\0" in raw:
        return raw
    folded = os.path.abspath(raw)
    return folded + os.sep if raw.endswith(("/", "\\")) else folded


def join_target(source: Path, target: str) -> Path:
    """join_raw 결과를 문자열로만 정규화한 절대 경로. 표기 대조(classify_target)에 쓴다.

    resolve()는 윈도우와 macOS에서 경로의 대소문자를 디스크 표기로 고치고
    심볼릭 링크를 풀어, classify_target이 대소문자 불일치를 보지 못하게 한다.
    """
    return Path(os.path.abspath(join_raw(source, target)))


def _local_link(target: str) -> "str | None":
    """링크 대상에서 앵커를 뗀 로컬 경로. 외부 링크(2글자 이상 스킴)나 앵커뿐이면 None."""
    if SCHEME_RE.match(target):  # https:, mailto: 등
        return None
    target = target.split("#", 1)[0]
    return target or None


def resolve_link(source: Path, target: str) -> "Path | None":
    """상대 링크를 표기 대조용 경로로 해석(join_target). 외부/앵커 링크는 None."""
    local = _local_link(target)
    return None if local is None else join_target(source, local)


def raw_link(source: Path, target: str) -> "str | None":
    """상대 링크를 실재 확인용 경로로 잇는다(join_raw). 외부/앵커 링크는 None."""
    local = _local_link(target)
    return None if local is None else join_raw(source, local)


def classify_target(root: Path, target: Path, raw: "str | None" = None) -> str:
    """링크 대상의 실재를 OS 특성에 기대지 않고 판정한다 (locate_target의 판정만)."""
    return locate_target(root, target, raw)[0]


def _inside(path: str, root: Path) -> bool:
    """실제 경로 path가 루트의 실제 경로 안이면 참."""
    top = os.path.realpath(str(root))
    try:
        return os.path.commonpath([path, top]) == top
    except ValueError:  # 윈도우에서 드라이브가 다름
        return False


def locate_target(
    root: Path, target: Path, raw: "str | None" = None,
) -> "tuple[str, str | None, bool]":
    """링크 대상의 실재를 OS 특성에 기대지 않고 판정하고, 실제로 읽을 경로를 돌려준다.

    반환은 (판정, 실제 경로, 실제 경로가 루트 안인가)다. 실제 경로는 판정이
    exact, nfc, case일 때만 있고 링크를 모두 푼 경로(realpath)다. exact이면
    raw를 OS가 푼 경로, nfc와 case이면 대조로 찾은 디스크 엔트리다.
    절 참조처럼 대상 내용을 읽는 검사는 이 경로를 읽고, 루트 밖이면 읽지 않는다.

    판정: "exact"(표기까지 일치, 또는 링크 폴더 뒤 .. 을 거친 대상. _via_link) /
          "nfc"(유니코드 정규화만 다름) / "case"(대소문자만 다름) /
          "missing"(없음) / "outside"(접은 경로가 루트 밖).

    exists()는 대소문자 무시 파일시스템(윈도우, 기본 macOS)에서 잘못된
    표기도 True가 되고, 리눅스에서는 NFC/NFD 차이로 False가 되어 OS마다
    결과가 갈린다. 디렉토리 엔트리를 직접 대조해 판정을 통일한다.
    target은 join_target이 문자열로 정규화한 절대 경로이고, root도 같은
    방식(abspath)으로 맞춰 비교한다. 표기가 맞아도 실제로 열리지 않는 대상
    (끊어진 심볼릭 링크나 정션)은 "missing"이다. 표기까지 일치하면 실재는
    raw(접지 않은 결합 경로, 없으면 대조한 경로)로 OS에 확인한다. 링크 폴더
    뒤의 .. 을 문자열로 접은 경로는 실제 대상과 다를 수 있기 때문이다.
    """
    try:
        rel = target.relative_to(os.path.abspath(root))
    except ValueError:
        return "outside", None, False
    current = root
    verdict = "exact"
    for part in rel.parts:
        entries = _folder_entries(current)
        if entries is None:
            # 목록 불가(부재 또는 접근 불가)는 정적 감사 관점에서 해당 경로
            # 성분이 없는 것으로 본다. 환경성 오류의 구분은 정적 도구 범위 밖.
            return _via_link(root, raw)
        if part in entries:
            current = entries[part]
            continue
        nfc_match = next((n for n in entries if nfc(n) == nfc(part)), None)
        if nfc_match is not None:
            current = entries[nfc_match]
            verdict = "nfc" if verdict == "exact" else verdict
            continue
        case_match = next(
            (n for n in entries if nfc(n).casefold() == nfc(part).casefold()), None
        )
        if case_match is not None:
            current = entries[case_match]
            verdict = "case"
            continue
        return _via_link(root, raw)
    check = raw if verdict == "exact" and raw is not None else str(current)
    if "\0" in check:
        return "missing", None, False
    real = os.path.realpath(check)
    if not os.path.exists(check):
        # POSIX는 없는 폴더 뒤의 .. 을 열지 못한다. 윈도우처럼 글자대로 접어(realpath는 있는
        # 링크는 따라간다) 한 번 더 본다. 끝이 / 나 /. 이면 realpath가 그 폴더 조건을 지우므로
        # 다시 보지 않는다.
        parts = re.split(r"[\\/]", check)
        if ".." not in parts or parts[-1] in ("", ".") or not os.path.exists(real):
            return "missing", None, False
    return verdict, real, _inside(real, root)


def _via_link(root: Path, raw: "str | None") -> "tuple[str, str | None, bool]":
    """접은 경로에 엔트리가 없을 때의 판정.

    raw에 .. 성분이 있고 OS가 raw를 열면, 링크 폴더를 따라간 뒤 .. 을 푼
    대상이라 표기 대조 없이 exact로 본다(POSIX의 alias/../x.md). .. 이
    없는 raw는 접은 경로와 같은 대상이므로 OS가 열어도(윈도우가 끝 점을
    떼어 여는 이름 등) missing이다.
    """
    if raw is not None and os.pardir in Path(raw).parts and os.path.exists(raw):
        real = os.path.realpath(raw)
        return "exact", real, _inside(real, root)
    return "missing", None, False


def link_text_points_to_real(root: Path, source: Path, disp: str, target_path: str) -> bool:
    """파일명 형태의 링크 표시텍스트가 링크 대상 자체를 가리키는지 판정.

    대상은 링크를 둔 문서 위치에서 링크 대상을 풀어낸 경로(해석된 대상)다.
    정당한 형태 (writing-style/markdown-link-display-text.md):
      1. / 없는 표시텍스트는 대상 파일명(basename)과 같다 -
         [AGENTS.md](daily/AGENTS.md).
      2. / 로 끝나는 폴더 표기는 그 폴더명이 해석된 대상의 루트 상대 경로
         성분에 있다 - [knowledge/](../knowledge/AGENTS.md). 루트 밖 대상은
         링크 대상 문자열의 성분과 대조한다.
      3. 그 밖의 경로형은 루트나 문서 기준으로 정규화한 결과가 대상과 같거나
         (루트 기준 경로, 대상 문자열 그대로, ./x.md 등), . 과 .. 없이 해석된
         대상의 루트 상대 경로 끝 성분과 같다 -
         [agent-roles/epistemic-auditor.md](../agent-roles/epistemic-auditor.md).
         루트 밖 대상은 끝부분 형태를 받지 않는다.
    경로는 심링크를 따르지 않고 문자열로 정규화하며, 표시텍스트, 링크 대상,
    파일시스템에서 온 문서와 루트 경로를 모두 NFC로 맞춘다. 대상의 실존은
    check_links 소관이라 여기서 보지 않는다. 어느 형태도 아니면 없는 파일이나
    다른 위치를 지칭하는 오도로 본다.
    """
    disp = nfc(disp)
    target_path = nfc(target_path)
    base_dir = nfc(os.path.abspath(str(source.parent)))
    root_dir = nfc(os.path.abspath(str(root)))
    target = os.path.normpath(os.path.join(base_dir, target_path))
    try:
        rel = os.path.relpath(target, root_dir)
    except ValueError:
        rel = None  # 윈도우에서 드라이브가 다름 (루트 밖)
    if rel is not None and (rel == os.pardir or rel.startswith(os.pardir + os.sep)):
        rel = None  # 루트 밖
    rel_parts = rel.split(os.sep) if rel is not None else None
    if disp.endswith("/"):
        disp_base = disp.rstrip("/").rsplit("/", 1)[-1]
        if rel_parts is None:
            return disp_base in target_path.split("/")
        return disp_base in rel_parts
    if "/" not in disp:
        return disp == os.path.basename(target)
    for base in (root_dir, base_dir):
        if os.path.normpath(os.path.join(base, disp)) == target:
            return True
    disp_parts = disp.split("/")
    # 해석된 경로 성분에는 빈 성분, . , .. 이 없어 아래 비교로도 걸러지나
    # 끝부분 형태의 조건을 드러내려고 먼저 거부한다.
    if {"", ".", ".."} & set(disp_parts):
        return False
    if rel_parts is None:
        return False  # 루트 밖 대상은 끝부분 형태를 받지 않는다
    return rel_parts[-len(disp_parts):] == disp_parts


def normalize_heading(text: str) -> str:
    """헤딩/섹션명 대조용 정규화.

    NFC, 번호 접두(N. ) 제거, 백틱 제거(섹션명이 인라인 코드로 경로를 감쌀 수
    있어 대조 전 제거), 연속 공백 축약. 헤딩과 참조 양측에 같은 정규화를 적용해
    표기 차이를 흡수한다.
    """
    s = ENUM_PREFIX_RE.sub("", nfc(text).strip())
    s = s.replace("`", "")
    return re.sub(r"\s+", " ", s).strip()


def headings_of(path: Path) -> "set[str]":
    """대상 파일의 헤딩 집합(정규화). 코드 펜스(``` 와 ~~~)와 HTML 주석 안의 헤딩은 제외."""
    body = re.sub(r"```.*?```|~~~.*?~~~|<!--.*?-->", "", body_of(path), flags=re.DOTALL)
    return {normalize_heading(h) for h in HEADING_RE.findall(body)}


def content_dirs(root: Path):
    """디스크립터 검사 대상 폴더 순회.

    점으로 시작하는 폴더와 도구 전용 폴더(EXEMPT_DIRS)와 그 하위, 중첩 git
    레포, 심볼릭 링크와 정션은 walk_paths가 제외한다.
    implementation/ 하위 프로젝트 내부(소스 트리)는 제외한다 - 직할
    문서 폴더 AGENTS/만 대상 (ref: folder-structure.md "폴더 구조와 디스크립터"
    implementation 예외).
    루트 자신도 디스크립터(루트 AGENTS.md)를 가진다.
    """
    yield root
    for path in walk_paths(root):
        if not path.is_dir():
            continue
        parts = path.relative_to(root).parts
        if len(parts) >= 2 and parts[0] == IMPLEMENTATION_DIR and parts[1] != "AGENTS":
            continue
        yield path

