"""문서 간 링크와 참조 정합 검사.

공용 인프라는 _audit_core, 오케스트레이션은 audit.py.
"""
import os
import re
import urllib.parse
from pathlib import Path

from _audit_core import *  # noqa: F401,F403 - Finding, 상수, 공용 헬퍼

# 파일명 뒤에 큰따옴표로 인용 섹션을 붙인 표시텍스트: x.md "섹션"
LINK_TEXT_SECTION_RE = re.compile(r'^(\S+)\s+"[^"]*"$')


def check_links(root: Path) -> list[Finding]:
    out: list[Finding] = []
    for path in iter_md_files(root):
        rel = str(path.relative_to(root))
        for raw in links_in(path):
            resolved = resolve_link(path, raw)
            if resolved is None:
                continue
            joined = raw_link(path, raw)
            verdict = classify_target(root, resolved, joined)
            if verdict == "outside":
                if not os.path.exists(joined):
                    out.append(Finding(VIOLATION, "link", rel, f"깨진 링크(루트 밖) -> {raw}"))
            elif verdict == "missing":
                out.append(Finding(VIOLATION, "link", rel, f"깨진 링크 -> {raw}"))
            elif verdict == "case":
                out.append(Finding(VIOLATION, "link", rel, f"대소문자 불일치 링크 (리눅스에서 깨짐) -> {raw}"))
            elif verdict == "nfc":
                out.append(Finding(WARNING, "link", rel, f"유니코드 정규화 불일치 링크 (OS 간 상이 위험) -> {raw}"))
    return out


# 대상에 공백이 든 링크. LINK_RE는 공백 든 대상을 링크로 인식하지 않으므로
# 깨진 링크 검사에도 걸리지 않고 조용히 통과한다. 링크 제목 문법
# [x](path "title")은 정당하므로 제외한다.
SPACED_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\n]*\s[^)\n]*)\)")
LINK_TITLE_RE = re.compile(r"""^\S+\s+(?:"[^"]*"|'[^']*')$""")
# 파일이나 폴더 링크로 보이는 대상만 검사한다(확장자나 / 로 끝남, 앵커 허용).
# 대괄호 뒤에 괄호 설명을 붙인 일반 문장을 링크로 오인하지 않기 위함이다.
DOC_TARGET_RE = re.compile(r"(\.[A-Za-z0-9]{1,8}(#.*)?|/)$")


def check_link_whitespace(root: Path) -> list[Finding]:
    """링크 대상에 공백이 든 로컬 파일, 폴더 링크를 검출한다 (위반).

    링크 대상의 공백은 %20으로 쓴다 (ref: document-temporality.md). 공백 든
    대상은 링크 해석에서 빠져 실존 검사를 받지 못한다.
    """
    out: list[Finding] = []
    for path in iter_md_files(root):
        rel = str(path.relative_to(root))
        text = FRONT_MATTER_RE.sub("", read(path))
        text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
        text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
        text = re.sub(r"`[^`\n]*`", "", text)
        for target in SPACED_LINK_RE.findall(text):
            t = target.strip()
            if not re.search(r"\s", t):
                continue  # 대상 앞뒤 공백만 있음 (공백 든 대상이 아님)
            if SCHEME_RE.match(t) or LINK_TITLE_RE.match(t) or not DOC_TARGET_RE.search(t):
                continue
            out.append(Finding(
                VIOLATION, "link", rel,
                f"링크 대상에 공백 - %20으로 쓴다 -> ({target})",
            ))
    return out


def check_link_text(root: Path) -> list[Finding]:
    """마크다운 링크 표시텍스트가 링크 대상 자체를 가리키는지 검사.

    링크 대상은 check_links가 실존을 검사하지만 표시텍스트는 그 검사 밖이라,
    폐지된 파일명이나 옛 경로가 표시텍스트로 남으면 링크가 깨지지 않은 채
    독자를 없는 파일이나 다른 위치로 오도한다 (예: [strategy/overview.md](../AGENTS.md)는
    대상이 실존해 링크는 성립하나 표시텍스트 strategy/overview.md는 대상이 아님).
    본 검사가 그 사각을 닫는다. 정당한 형태는 link_text_points_to_real이
    정한다. 파일명 형태의 표시텍스트만 본다 - 공백 없이 (.md로 끝나거나
    / 를 포함한 것), 그리고 경로 성분 중 하나가 날짜 프리픽스로 시작하면서 .md나
    / 로 끝나는 것(날짜 문서와 폴더는 이름에 공백이 든다). 그 밖에 공백이 든
    자연어 문구와 타이틀은 제외된다. 표시텍스트 전체를 인라인 코드로 감싼 것은
    감싼 안쪽을, 파일명 뒤에 큰따옴표로 인용 섹션을 붙인 것은 앞의 파일명 부분을
    같은 기준으로 본다. 표시텍스트와 대상 모두 %20 등을 디코딩해 비교한다.
    """
    out: list[Finding] = []
    for path in iter_md_files(root):
        rel = str(path.relative_to(root))
        text = FRONT_MATTER_RE.sub("", read(path))
        text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
        text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
        # 인라인 코드 - 규약 설명의 예시 링크 오탐 방지. 링크 표시텍스트 맨 앞의
        # 인라인 코드([`x.md`](...))는 표시텍스트의 일부라 남긴다.
        text = re.sub(r"``[^\n]*?``", "", text)
        text = re.sub(
            r"`[^`\n]*`",
            lambda m: m.group(0) if m.string[m.start() - 1:m.start()] == "[" else "",
            text,
        )
        for disp, target in LINK_TEXT_RE.findall(text):
            disp_clean = disp.strip()
            m = LINK_TEXT_SECTION_RE.match(disp_clean)
            if m:
                disp_clean = m.group(1)  # 파일명 + 인용 섹션
            if (len(disp_clean) > 2 and disp_clean.startswith("`")
                    and disp_clean.endswith("`") and disp_clean.count("`") == 2):
                disp_clean = disp_clean[1:-1]  # 표시텍스트 전체를 감싼 인라인 코드
            elif "`" in disp_clean:
                continue  # 인라인 코드에 말이 붙은 문구 (`x.md`의 "절")
            disp_clean = urllib.parse.unquote(disp_clean)
            if not disp_clean:
                continue
            if " " in disp_clean and not (
                any(DATE_PREFIX_RE.match(c) for c in disp_clean.split("/"))
                and (disp_clean.endswith(".md") or disp_clean.endswith("/"))
            ):
                continue  # 자연어 문구/타이틀 (공백 든 날짜 문서, 폴더 이름은 검사)
            if not (disp_clean.endswith(".md") or "/" in disp_clean):
                continue  # 파일명 형태가 아님 (일반 텍스트)
            if SCHEME_RE.match(target):
                continue  # 외부 URL (https: 등)
            target_path = urllib.parse.unquote(target.split("#", 1)[0])
            if not target_path:
                continue  # 순수 앵커 링크 (#절)
            if link_text_points_to_real(root, path, disp_clean, target_path):
                continue
            out.append(Finding(
                VIOLATION, "link-text", rel,
                f"표시텍스트가 링크 대상을 가리키지 않음 -> [{disp}]({target})",
            ))
    return out


def check_section_refs(root: Path) -> list[Finding]:
    """로컬 .md 링크 뒤 인용 섹션명이 대상 파일 헤딩에 실존하는지 검사 (경고).

    링크의 파일 실존은 check_links가 보지만 인용 섹션명은 그 검사 밖이라, 섹션이
    개명/삭제되면 링크는 성립한 채 없는 섹션을 가리킨다 (dangling 섹션 참조). 본
    검사가 그 사각을 닫는다. 헤딩의 번호 접두(N. )는 참조가 생략하는 관례라
    정규화 후 대조한다. 대상 파일 부재는 check_links 소관이라 여기서 건너뛴다.
    오탐 위험(섹션 아닌 인용문) 때문에 경고 수준으로 둔다.
    """
    out: list[Finding] = []
    heading_cache: "dict[Path, set[str] | None]" = {}
    for path in iter_md_files(root):
        rel = str(path.relative_to(root))
        text = FRONT_MATTER_RE.sub("", read(path))
        # 코드 펜스만 제거한다. 인라인 코드는 남긴다 - 섹션명이 경로를 백틱으로
        # 감쌀 수 있어(예: "`evidence/reference/` 폴더 처리") 제거하면 섹션명이 훼손된다.
        # 백틱 자체는 normalize_heading이 양측에서 대칭 제거한다.
        text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
        for target, section in SECTION_REF_RE.findall(text):
            resolved = resolve_link(path, target)
            if resolved is None:
                continue
            verdict, real, inside = locate_target(root, resolved, raw_link(path, target))
            if verdict in ("missing", "outside", "case", "nfc") or not inside:
                # 대상 부재, 대소문자와 유니코드 정규화 불일치는 check_links가
                # 위반이나 경고로 잡는다. 표기가 다른 대상은 OS에 따라 열리거나
                # 열리지 않아 건너뛴다. 링크를 따라 루트 밖으로 나간 대상은
                # 읽지 않는다.
                continue
            if real not in heading_cache:
                try:
                    heading_cache[real] = headings_of(Path(real))
                except OSError:
                    heading_cache[real] = None
            hs = heading_cache[real]
            if hs is None or normalize_heading(section) in hs:
                continue
            out.append(Finding(
                WARNING, "section-ref", rel,
                f'인용 섹션명이 대상 헤딩에 없음 -> ({target}) "{section}"',
            ))
    return out


# 참조 표지 검사 (see: writing-style/reference-markers.md).
# 표지는 줄 머리(목록 기호, 인용 기호, 각주 정의 뒤)나 여는 괄호 바로 뒤에 올
# 때만 표지로 본다 - 산문 한가운데의 "see:" 같은 문자열은 표지가 아니다.
OLD_MARKER_RE = re.compile(r"(?<![\w.])(cf|ref)\.(?=\s)")
LINE_HEAD_RE = re.compile(r"^\s*(?:(?:[-*+]|\d+\.|>)\s+)*(?:\[\^[^\]\s]+\]:\s*)?")
HEAD_MARKER_RE = re.compile(r"^(ref|sub|see):(.*)$")
PAREN_MARKER_RE = re.compile(r"\((ref|sub|see):([^)]*)")
# 괄호 안이나 줄 머리 표지의 줄에서 세미콜론 뒤에 온 표지(`(ref: A; see: B)`).
SEMI_MARKER_RE = re.compile(r";\s*(ref|sub|see):([^);]*)")
_LINK_UNIT = r'\[[^\]]*\]\([^)\s]+\)(?:\s*"[^"\n]*")?'
# 명사에 바로 붙인 동격 괄호(예: 히스토리 문서([x](x)))는 그 명사를 가리키는 녹인
# 링크라 제외하고, 공백 뒤에 따로 둔 괄호만 본다.
PAREN_LINK_ONLY_RE = re.compile(rf"(?:^|(?<=\s))\(\s*{_LINK_UNIT}(?:\s*,\s*{_LINK_UNIT})*\s*\)")


def _semicolon_markers(line: str, head_marker: "str | None") -> "list[tuple[re.Match, int]]":
    """세미콜론 뒤 표지와 그 범위 끝. 감싼 괄호가 있으면 그 괄호 끝, 없으면 줄 머리
    표지가 있을 때만 줄 끝까지 걸린다. 그 밖의 산문 속 "; see:"는 표지가 아니다."""
    ends = [(p.start(), _paren_end(line, p.start())) for p in re.finditer(r"\(", line)]
    out = []
    for m in SEMI_MARKER_RE.finditer(line):
        outer = [e for s, e in ends if s < m.start() < e]
        if outer:
            out.append((m, min(outer)))
        elif head_marker:
            out.append((m, len(line)))
    return out


def _marker_tail_problem(marker: str, tail: str) -> "str | None":
    """표지 뒤 형태 판정. 문제가 없으면 None.

    세 표지 모두 링크나, 링크하기 어려운 대상의 설명으로 잇는다. 설명이 워크스페이스
    안 문서를 제목만 적은 것인지는 기계로 가를 수 없어 의미 감사 소관이다.
    """
    if not tail.startswith(" ") or not tail.strip():
        return f"{marker}: 뒤에 공백 한 칸과 링크나 설명이 와야 한다"
    return None


def check_reference_markers(root: Path) -> list[Finding]:
    """참조 표기 규약 검사.

    - 폐지된 옛 표기 `cf.`, `ref.` - 위반.
    - 표지(ref:, sub:, see:) 뒤 형태 불량 - 위반.
    - 표지 없이 공백 뒤 괄호에 둔 링크(괄호 안이 링크뿐) - 경고. 문장 속에 녹은
      링크인지의 경계가 모호할 수 있어 경고로 둔다. 표 행은 표지를 생략할 수 있는
      형태라 이 경고를 내지 않고 옛 표기와 형태 불량만 본다.
    링크만 있는 목록 항목은 보지 않는다. 표지를 생략할 수 있는 색인 목록과 표지를
    달아야 하는 참고 목록이 형태로 갈리지 않아 의미 감사 소관이다.
    코드 펜스, 인라인 코드, HTML 주석 안은 예시나 메타 서술이라 보지 않는다. 판정은
    인라인 코드를 한 글자 자리표로 바꾼 줄로 하고, 메시지에는 원래 줄을 인용한다.
    지우지 않고 자리표를 두는 것은 표지 뒤 대상이 인라인 코드일 때 꼬리가 비었다고
    오판하지 않기 위해서다.
    생성 색인 쪽 파일은 사용자가 고칠 수 없으므로 뺀다(항목 20과 같은 원칙).
    """
    out: list[Finding] = []
    for path in iter_md_files(root):
        if INDEX_PAGE_RE.match(path.name):
            continue
        rel = str(path.relative_to(root))
        text = FRONT_MATTER_RE.sub("", read(path))
        text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
        text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
        for raw in text.splitlines():
            line = re.sub(r"`[^`\n]*`", "C", raw)
            quote = raw.strip()[:60]
            in_table = line.lstrip().startswith("|")
            for m in OLD_MARKER_RE.finditer(line):
                out.append(Finding(
                    VIOLATION, "ref-marker", rel,
                    f"폐지된 참조 표기 {m.group(1)}. - ref:, sub:, see: 표지로 바꾼다 -> {quote}",
                ))
            rest = line[LINE_HEAD_RE.match(line).end():].rstrip()
            head = None if in_table else HEAD_MARKER_RE.match(rest)
            if head:
                problem = _marker_tail_problem(head.group(1), head.group(2))
                if problem:
                    out.append(Finding(VIOLATION, "ref-marker", rel, f"{problem} -> {quote}"))
            pms = list(PAREN_MARKER_RE.finditer(line))
            pms += [m for m, _ in _semicolon_markers(line, head and head.group(1))]
            for pm in pms:
                problem = _marker_tail_problem(pm.group(1), pm.group(2))
                if problem:
                    out.append(Finding(VIOLATION, "ref-marker", rel, f"{problem} -> {quote}"))
            if in_table:
                continue
            for pm in PAREN_LINK_ONLY_RE.finditer(line):
                out.append(Finding(
                    WARNING, "ref-marker", rel,
                    f"표지 없이 괄호에 둔 링크 - ref:, sub:, see:를 단다 -> {quote}",
                ))
    return out


def check_imports(root: Path) -> list[Finding]:
    """`@` 가져오기 줄의 대상 실재 검사.

    줄 전체가 @경로인 줄만 가져오기로 본다. 대상은 줄을 둔 파일 위치 기준이며
    링크 검사와 같은 판정(classify_target)을 쓴다. 없거나 대소문자만 다르면
    위반, 유니코드 정규화만 다르면 경고다. 루트 밖 대상은 실재만 본다. 묶음
    세부 폴더 안의 가져오기는 경고한다. 검사 파일은 iter_md_files의 파일과 각
    폴더의 CLAUDE.md다.
    """
    files = set(iter_md_files(root))
    for d in content_dirs(root):
        pointer = d / "CLAUDE.md"
        if pointer.is_file() and not is_excluded(root, pointer):
            files.add(pointer)
    out: list[Finding] = []
    for path in sorted(files):
        rel = str(path.relative_to(root))
        for lineno, raw in imports_in(path):
            joined = join_raw(path, raw)
            verdict = classify_target(root, join_target(path, raw), joined)
            if verdict == "missing" or (verdict == "outside" and not os.path.exists(joined)):
                out.append(Finding(VIOLATION, "import", rel, f"{lineno}행 가져오기 대상 없음 -> @{raw}"))
            elif verdict == "case":
                out.append(Finding(
                    VIOLATION, "import", rel,
                    f"{lineno}행 대소문자 불일치 가져오기 (리눅스에서 깨짐) -> @{raw}",
                ))
            elif verdict == "nfc":
                out.append(Finding(
                    WARNING, "import", rel,
                    f"{lineno}행 유니코드 정규화 불일치 가져오기 (OS 간 상이 위험) -> @{raw}",
                ))
            if in_bundle_detail(root, path.parent):
                out.append(Finding(
                    WARNING, "import", rel,
                    f"{lineno}행 묶음 세부 문서 안의 가져오기. 가져오기는 폴더 AGENTS.md와 묶음 요지에만 둔다",
                ))
    return out


# 근거 링크의 범주 순서. 뒤 자리 문서가 앞 자리 문서를 가리킨다
# (ref: epistemic-structure/AGENTS/epistemic-rules/category-links.md).
CATEGORY_ORDER = ("experiments", "knowledge", "direction", "strategy", "ontology", "specification")
# ontology는 용어 링크로 어느 범주에서나 가리킬 수 있어 대상일 때 방향을 보지 않는다.
ONTOLOGY_RANK = CATEGORY_ORDER.index("ontology")
# 이 제목 아래 절의 링크는 출처 표기라 방향을 보지 않는다.
SOURCE_SECTION_TITLES = {"출처", "근거 자료"}
_HEADING_LINE_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


def category_rank(root: Path, path: Path) -> "int | None":
    """문서 path의 범주 순서 자리. 자리는 evidence/experiments/나 epistemic-structure/ 바로 아래 범주 폴더로 정한다.
    순서 밖(규범 폴더, 디스크립터, CLAUDE.md, 색인, epistemic-structure 직속의 범주 부모 문서,
    두 폴더 밖, 그 밖의 범주 폴더)이면 None.
    """
    try:
        parts = path.relative_to(os.path.abspath(root)).parts
    except ValueError:
        return None
    if len(parts) < 3:
        return None
    if parts[0] != "epistemic-structure" and "/".join(parts[:2]) != EXPERIMENTS_DIR:
        return None
    name = parts[-1]
    if name in (DESCRIPTOR_NAME, "CLAUDE.md") or is_index_file(name) or NORMS_DIR_NAME in parts[:-1]:
        return None
    return CATEGORY_ORDER.index(parts[1]) if parts[1] in CATEGORY_ORDER else None


def _paren_end(line: str, start: int) -> int:
    """line[start]의 여는 괄호와 짝이 맞는 닫는 괄호 위치. 짝이 없으면 줄 끝."""
    depth = 0
    for i in range(start, len(line)):
        if line[i] == "(":
            depth += 1
        elif line[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    return len(line)


def marked_links(line: str) -> "list[tuple[str, str | None]]":
    """줄 안 링크마다 (대상, 표지)를 낸다. 표지는 ref, sub, see 또는 None.

    표지 인식은 check_reference_markers와 같다(줄 머리, 여는 괄호 바로 뒤, 괄호나 줄 머리
    표지의 줄 안 세미콜론 뒤. 표 행은 줄 머리를 보지 않는다).
    링크는 자기를 감싼 가장 안쪽 괄호 표지를, 없으면 줄 머리 표지를 받는다. 괄호 표지의
    범위는 짝이 맞는 닫는 괄호까지, 줄 머리 표지는 줄 끝까지라 쉼표로 나열한 링크도 모두
    그 표지를 받는다. 괄호 안에서 세미콜론 뒤에 온 표지(`(ref: A; see: B)`)는 거기서
    그 괄호 끝까지를 덮는다.
    """
    head_marker = None
    if not line.lstrip().startswith("|"):
        hm = HEAD_MARKER_RE.match(line[LINE_HEAD_RE.match(line).end():])
        head_marker = hm.group(1) if hm else None
    spans = [(m.start(), _paren_end(line, m.start()), m.group(1))
             for m in re.finditer(r"\((ref|sub|see):", line)]
    spans += [(m.start(), end, m.group(1)) for m, end in _semicolon_markers(line, head_marker)]
    out: "list[tuple[str, str | None]]" = []
    for lm in LINK_RE.finditer(line):
        inner = [s for s in spans if s[0] < lm.start() and lm.end() <= s[1]]
        marker = max(inner)[2] if inner else head_marker
        out.append((lm.group(1), marker))
    return out


SPEC_RANK = CATEGORY_ORDER.index("specification")


def _is_implementation(root: Path, resolved: "Path | None") -> bool:
    """resolved가 implementation/ 아래 구현물인가. 그 안의 규범 폴더, 디스크립터, 색인은 아니다."""
    if resolved is None:
        return False
    try:
        parts = resolved.relative_to(os.path.abspath(root)).parts
    except ValueError:
        return False
    if len(parts) < 2 or parts[0] != "implementation":
        return False
    return not (parts[-1] in (DESCRIPTOR_NAME, "CLAUDE.md") or is_index_file(parts[-1])
                or NORMS_DIR_NAME in parts[:-1])


def check_category_order(root: Path) -> list[Finding]:
    """근거 링크(ref:, sub:)의 범주 순서 검사 (위반).

    문서가 순서 evidence/experiments, knowledge, direction, strategy, ontology, specification에서 자기보다 뒤 자리 문서를 ref:나 sub:로
    가리키면 위반으로 낸다. 명세 문서가 표지와 관계없이 implementation/ 아래 구현물을 가리켜도
    위반으로 낸다(구현이 명세를 가리킨다). 이 구현물 경우 밖에서는 출발이나 대상이 순서 밖(category_rank가 None. evidence/reference/ 등
    epistemic-structure 밖 포함)이거나 대상이 ontology면 보지 않는다. 같은 자리 안의
    방향, 표지 없는 링크, see: 링크는 보지 않는다(의미 감사 몫). "출처", "근거 자료"
    제목 아래 절(같거나 높은 레벨의 다음 제목 전까지)의 링크와 코드 펜스, 인라인 코드,
    HTML 주석 안은 뺀다. 대상의 실존은 check_links 소관이라 보지 않는다.
    """
    out: list[Finding] = []
    for path in iter_md_files(root):
        src = category_rank(root, path)
        if src is None:
            continue
        rel = str(path.relative_to(root))
        text = FRONT_MATTER_RE.sub("", read(path))
        text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
        text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
        source_level = None  # 출처 절 안이면 그 제목 레벨
        for raw in text.splitlines():
            hm = _HEADING_LINE_RE.match(raw)
            if hm:
                level = len(hm.group(1))
                if source_level is not None and level <= source_level:
                    source_level = None
                if source_level is None and normalize_heading(hm.group(2)) in SOURCE_SECTION_TITLES:
                    source_level = level
                continue
            if source_level is not None:
                continue
            line = re.sub(r"`[^`\n]*`", "C", raw)
            for target, marker in marked_links(line):
                resolved = resolve_link(path, target)
                if src == SPEC_RANK and _is_implementation(root, resolved):
                    out.append(Finding(
                        VIOLATION, "category-order", rel,
                        f"명세가 구현을 가리킨다. 구현이 명세를 가리키게 뒤집는다 -> {target}",
                    ))
                    continue
                if marker not in ("ref", "sub"):
                    continue
                dst = None if resolved is None else category_rank(root, resolved)
                if dst is None or dst <= src or dst == ONTOLOGY_RANK:
                    continue
                out.append(Finding(
                    VIOLATION, "category-order", rel,
                    f"근거 링크가 범주 순서를 거스른다({CATEGORY_ORDER[src]} -> "
                    f"{CATEGORY_ORDER[dst]}) -> {target}",
                ))
    return out
