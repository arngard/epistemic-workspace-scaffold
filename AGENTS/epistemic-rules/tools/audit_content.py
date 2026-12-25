"""문서 내용(분량, 시간성 혼합, 문장 부호, 온톨로지 문서의 절) 검사.

공용 인프라는 _audit_core, 오케스트레이션은 audit.py.
"""
import re
import urllib.parse
from pathlib import Path

from _audit_core import *  # noqa: F401,F403 - Finding, 상수, 공용 헬퍼


def check_size(root: Path) -> list[Finding]:
    """문서 유형별 분량 임계.

    히스토리 문서(날짜 폴더의 하위 문서 포함)는 시간순 누적이 본질이라 완화, 진입층/디스크립터
    (AGENTS.md)는 폴더 규칙과 하위 구성을 한 파일에 담아 완화, 그 외 일반 노드는
    기본 임계. 생성 색인 쪽 파일도 일반 임계를 받아 쪽 나누기 오류를 잡는다.
    """
    out: list[Finding] = []
    for path in iter_md_files(root):
        length = text_size(body_of(path))
        if is_history_document(root, path):
            limit = SIZE_LIMIT_TEMPORAL
        elif path.name == DESCRIPTOR_NAME:
            limit = SIZE_LIMIT_DESCRIPTOR
        else:
            limit = SIZE_LIMIT_NODE
        if length > limit:
            out.append(Finding(
                WARNING, "size", str(path.relative_to(root)),
                f"공백 제외 {length}자 (> {limit}). 여러 관심사가 섞였는지 사람/LLM 판단 필요",
            ))
    return out


def check_temporality_mix(root: Path) -> list[Finding]:
    """현재적 문서 본문의 날짜 헤더/불릿 반복을 검출.

    시간순 로그가 현재적 문서에 누적되는 하이브리드화 신호.
    워크로그(TASK_TREE, STATUS)는 별도 룰이 있어 제외.
    """
    out: list[Finding] = []
    worklog = (root / WORKLOG_DIR).resolve()
    for path in iter_md_files(root):
        if is_history_document(root, path):
            continue
        if worklog in path.resolve().parents:
            continue
        body = body_of(path)
        # 코드 블록 안 예시 날짜 제외
        body = re.sub(r"```.*?```", "", body, flags=re.DOTALL)
        hits = len(DATE_LINE_RE.findall(body))
        if hits > TEMPORAL_MIX_REPEAT:
            out.append(Finding(
                WARNING, "temporality", str(path.relative_to(root)),
                f"날짜 헤더/불릿 {hits}회 반복 (> {TEMPORAL_MIX_REPEAT}). "
                "시간성 혼합 검토 - 히스토리 문서로 분리 대상인지",
            ))
    return out


def check_ascii_punctuation(root: Path) -> list[Finding]:
    """문서 본문의 비ASCII 문장 부호를 검출한다 (경고).

    writing-style/ascii-punctuation.md가 규정하는 ASCII 우선 표기를 검사한다.
    코드 펜스, 인라인 코드, HTML
    주석은 검사 전 제거하므로 코드와 고정폭 box-drawing 트리는 제외된다.
    백틱으로 감싼 부호 원형도 검출되지 않으며, 부호를 가리키는 표기를 이름과
    코드포인트로 쓰는 일은 규칙이 맡는다. 인용 블록이 사용자나 외부 텍스트를
    그대로 옮긴 직접 인용인지는 정적으로 판별할 수 없어 경고 수준으로 둔다 - 위반 격상은 규약 SSOT 소유자 결정.

    파일당 문자 종류별 1건만 보고한다 (같은 문자 반복은 소음이라 접는다).
    생성 색인 쪽 파일은 사용자가 고칠 수 없으므로 빼고, 그 원본인 description은
    항목 28이 원본 위치에서 검사한다.
    """
    out: list[Finding] = []
    for path in iter_md_files(root):
        if INDEX_PAGE_RE.match(path.name):
            continue
        rel = str(path.relative_to(root))
        text = FRONT_MATTER_RE.sub("", read(path))
        text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
        text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
        text = re.sub(r"`[^`\n]*`", "", text)
        for ch, hint in NON_ASCII_PUNCT.items():
            if ch in text:
                out.append(Finding(
                    WARNING, "ascii-punct", rel,
                    f"비ASCII 문장 부호 '{ch}' (U+{ord(ch):04X}) - {hint}",
                ))
    return out


def check_ontology_documents(root: Path) -> list[Finding]:
    """온톨로지 개념 문서의 필수 절과 ontology/ 직속 개념 문서 검사 (항목 34, 모두 경고).

    - 네 구성 요소 폴더 아래 문서(하위 문서 폴더 아래 포함)에서 그 구성 요소가 늘
      두는 절(ONTOLOGY_SECTIONS)의 헤딩이 없으면 검출한다.
    - ontology/ 직속에 네 구성 요소의 부모 문서가 아닌 문서가 있으면 검출한다.
    - ontology/ 직속에 네 구성 요소 밖 폴더(도메인 폴더 등)가 있으면 폴더마다 한 번
      검출한다. 그 아래 문서는 절 검사를 하지 않는다. 옮길 곳이 정해지지 않아서다.
    디스크립터, CLAUDE.md, 색인, 규범 폴더는 보지 않는다. 경고로 두는 것은 상류를
    받은 워크스페이스가 기존 온톨로지 문서를 새 형식으로 옮기기 전에도 머지를 막지
    않으려는 것이다 (ref: epistemic-structure/ontology/AGENTS/epistemic-rules.md).
    """
    out: list[Finding] = []
    base = root / ONTOLOGY_DIR
    if not base.is_dir():
        return out
    for d in sorted(base.iterdir()):
        if not d.is_dir() or d.name in ONTOLOGY_SECTIONS or d.name == NORMS_DIR_NAME:
            continue
        if is_link(d) or is_excluded(root, d):
            continue
        out.append(Finding(
            WARNING, "ontology", d.relative_to(root).as_posix() + "/",
            "네 구성 요소 폴더 밖 폴더. ontology/ 아래에는 entity, relation, abstract, "
            "function 폴더만 두고, 개념 문서는 맞는 구성 요소 폴더로 옮긴다",
        ))
    prefix = tuple(ONTOLOGY_DIR.split("/"))
    for p in iter_md_files(root):
        parts = p.relative_to(root).parts
        if parts[:len(prefix)] != prefix or len(parts) == len(prefix):
            continue
        if p.name in (DESCRIPTOR_NAME, *EXEMPT_FILENAMES) or is_index_file(p.name):
            continue
        if in_norms_dir(root, p.parent):
            continue
        rel = p.relative_to(root).as_posix()
        if len(parts) == len(prefix) + 1:
            if p.stem not in ONTOLOGY_SECTIONS:
                out.append(Finding(
                    WARNING, "ontology", rel,
                    "ontology/ 직속에는 네 구성 요소(entity, relation, abstract, function)의 "
                    "부모 문서만 둔다. 개념 문서는 맞는 구성 요소 폴더로 옮긴다",
                ))
            continue
        required = ONTOLOGY_SECTIONS.get(parts[len(prefix)])
        if required is None:
            continue  # 네 구성 요소 밖 폴더는 위에서 폴더 단위로 낸다
        heads = headings_of(p)
        missing = [s for s in required if s not in heads]
        if missing:
            out.append(Finding(
                WARNING, "ontology", rel,
                f"{parts[len(prefix)]} 문서의 필수 절 누락 - {', '.join(missing)} "
                f"(ref: {ONTOLOGY_DIR}/{parts[len(prefix)]}/AGENTS/epistemic-rules.md)",
            ))
    return out
