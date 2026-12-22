#!/usr/bin/env python3
"""
clean_docx_md.py — 清理 docx 转 Markdown 的常见格式问题

修复：
1. 字面量 \n 还原为真实换行
2. 软换行合并：同一段落被拆成多行时接回（可选，默认开启）
3. 标题层级规范化：## 前后补空行，避免标题黏在段落上
4. 列表项规范化：统一 - / * / 1. 风格，列表前补空行
5. 表格修复：列数对齐、分隔行补全、行首管道符顶格
6. 清理 docx 残留噪声：页眉页脚、批注标记、域代码、多余空行
7. 图片路径检查（只报告，不自动改）
8. 可选调用 Prettier

用法：
    python3 clean_docx_md.py 文档.md
    python3 clean_docx_md.py 文档.md --no-merge-softbreaks
    python3 clean_docx_md.py 文档.md --no-align
    python3 clean_docx_md.py 文档.md --prettier
"""

import re
import sys
import argparse
from pathlib import Path


# ---------- 1. 字面量换行 ----------
def restore_literal_newlines(text: str) -> str:
    return text.replace('\\n', '\n')


# ---------- 2. 清理 docx 残留噪声 ----------
NOISE_PATTERNS = [
    r'^\s*<!--\s*page\s*\d+\s*-->\s*$',
    r'^\s*\[\[?PAGE\]?\]\s*$',
    r'^\s*\{PAGE\}.*$',
    r'^\s*第\s*\d+\s*页\s*$',
    r'^\s*共\s*\d+\s*页\s*$',
    r'^\s*Page\s+\d+\s*(of\s+\d+)?\s*$',
    r'^\s*<w:.*?>\s*$',
    r'^\s*\[\^?\d+\]:.*$',
]

NOISE_RE = [re.compile(p, re.IGNORECASE) for p in NOISE_PATTERNS]


def remove_noise(text: str) -> str:
    lines = []
    for line in text.splitlines():
        if any(r.match(line) for r in NOISE_RE):
            continue
        lines.append(line)
    return '\n'.join(lines)


# ---------- 3. 标题规范化 ----------
HEADING_RE = re.compile(r'^(#{1,6})\s*(.+?)\s*$')


def normalize_headings(text: str) -> str:
    lines = text.splitlines()
    out = []
    for line in lines:
        m = HEADING_RE.match(line)
        if m:
            level = len(m.group(1))
            title = m.group(2).rstrip('#').strip()
            if out and out[-1].strip() != '':
                out.append('')
            out.append(f'{"#" * level} {title}')
            out.append('')
        else:
            out.append(line)
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(out))


# ---------- 4. 列表规范化 ----------
LIST_RE = re.compile(r'^(\s*)([-*+]|\d+[.)])\s+(.*)$')


def normalize_lists(text: str) -> str:
    lines = text.splitlines()
    out = []
    prev_was_list = False

    for line in lines:
        m = LIST_RE.match(line)
        if m:
            indent, marker, content = m.groups()
            if marker in ('*', '+'):
                marker = '-'
            if not prev_was_list and out and out[-1].strip() != '':
                out.append('')
            out.append(f'{indent}{marker} {content}')
            prev_was_list = True
        else:
            if line.strip() == '':
                prev_was_list = False
            elif not line.startswith(' ') and not line.startswith('\t'):
                prev_was_list = False
            out.append(line)

    return '\n'.join(out)


# ---------- 5. 软换行合并 ----------
SENTENCE_END_RE = re.compile(r'[。！？.!?：:；;]\s*$')


def merge_softbreaks(text: str) -> str:
    lines = text.splitlines()
    out = []
    i = 0
    n = len(lines)

    def is_special(s: str) -> bool:
        s = s.strip()
        return (
            s == ''
            or s.startswith('#')
            or s.startswith('|')
            or re.match(r'^([-*+]|\d+[.)])\s+', s) is not None
            or s.startswith('>')
            or s.startswith('```')
            or s.startswith('![')
        )

    while i < n:
        line = lines[i]
        if is_special(line) or SENTENCE_END_RE.search(line):
            out.append(line)
            i += 1
            continue

        merged = line.rstrip()
        j = i + 1
        while j < n and not is_special(lines[j]):
            nxt = lines[j].strip()
            if SENTENCE_END_RE.search(merged):
                break
            if merged and nxt and ord(merged[-1]) > 127 and ord(nxt[0]) > 127:
                merged += nxt
            else:
                merged += ' ' + nxt
            j += 1
        out.append(merged)
        i = j

    return '\n'.join(out)


# ---------- 6. 表格修复 ----------
def split_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith('|'):
        s = s[1:]
    if s.endswith('|'):
        s = s[:-1]
    return [c.strip() for c in s.split('|')]


def fix_tables(lines: list[str]) -> list[str]:
    out = []
    expected = None
    in_table = False
    need_sep = False

    for line in lines:
        stripped = line.strip()
        if not stripped.startswith('|'):
            if in_table:
                in_table = False
                expected = None
                need_sep = False
            out.append(line)
            continue

        cells = split_row(stripped)
        if not in_table:
            expected = len(cells)
            in_table = True
            out.append('| ' + ' | '.join(cells) + ' |')
            need_sep = True
            continue

        if all(re.fullmatch(r':?-{3,}:?', c) for c in cells if c):
            cells = ['---'] * expected
            out.append('| ' + ' | '.join(cells) + ' |')
            need_sep = False
            continue

        if need_sep:
            out.append('| ' + ' | '.join(['---'] * expected) + ' |')
            need_sep = False

        if len(cells) < expected:
            cells += [''] * (expected - len(cells))
        elif len(cells) > expected:
            cells = cells[:expected]
        out.append('| ' + ' | '.join(cells) + ' |')

    return out


def align_tables(lines: list[str]) -> list[str]:
    def display_width(s: str) -> int:
        return sum(2 if ord(ch) > 127 else 1 for ch in s)

    out = []
    i = 0
    n = len(lines)

    while i < n:
        if not lines[i].strip().startswith('|'):
            out.append(lines[i])
            i += 1
            continue

        block = []
        while i < n and lines[i].strip().startswith('|'):
            block.append(lines[i])
            i += 1

        if len(block) < 2:
            out.extend(block)
            continue

        rows = [split_row(b) for b in block]
        ncols = max(len(r) for r in rows)
        for r in rows:
            r += [''] * (ncols - len(r))

        widths = [0] * ncols
        for idx, r in enumerate(rows):
            if all(re.fullmatch(r':?-{3,}:?', c) for c in r if c):
                continue
            for j, cell in enumerate(r):
                widths[j] = max(widths[j], display_width(cell))

        for idx, r in enumerate(rows):
            if all(re.fullmatch(r':?-{3,}:?', c) for c in r if c):
                sep = ['-' * max(widths[j], 3) for j in range(ncols)]
                out.append('| ' + ' | '.join(sep) + ' |')
            else:
                cells = []
                for j, cell in enumerate(r):
                    pad = widths[j] - display_width(cell)
                    cells.append(cell + ' ' * pad)
                out.append('| ' + ' | '.join(cells) + ' |')

    return out


# ---------- 7. 图片路径检查 ----------
IMG_RE = re.compile(r'!\[[^\]]*\]\(([^)]+)\)')


def check_images(text: str, base_dir: Path) -> list[str]:
    missing = []
    for m in IMG_RE.finditer(text):
        path = m.group(1).strip()
        if path.startswith(('http://', 'https://', 'data:')):
            continue
        p = Path(path)
        if not p.is_absolute():
            p = base_dir / p
        if not p.exists():
            missing.append(path)
    return missing


# ---------- 主流程 ----------
def process(path: Path,
            merge_softbreaks_enabled: bool = True,
            do_align: bool = True,
            use_prettier: bool = False):
    text = path.read_text(encoding='utf-8')

    text = restore_literal_newlines(text)
    text = remove_noise(text)
    text = normalize_headings(text)
    text = normalize_lists(text)
    if merge_softbreaks_enabled:
        text = merge_softbreaks(text)

    lines = text.splitlines()
    lines = fix_tables(lines)
    if do_align:
        lines = align_tables(lines)

    text = '\n'.join(lines).rstrip() + '\n'
    path.write_text(text, encoding='utf-8')

    missing = check_images(text, path.parent)
    if missing:
        print('缺失图片：', file=sys.stderr)
        for m in missing:
            print(f'  - {m}', file=sys.stderr)

    if use_prettier:
        import subprocess
        try:
            subprocess.run(['npx', 'prettier', '--write', str(path)], check=True)
        except FileNotFoundError:
            print('未找到 npx，跳过 Prettier', file=sys.stderr)
        except subprocess.CalledProcessError as e:
            print(f'Prettier 执行失败：{e}', file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description='清理 docx 转 Markdown 的格式问题')
    parser.add_argument('path', help='待处理的 .md 文件')
    parser.add_argument('--no-merge-softbreaks', action='store_true',
                        help='不合并软换行（保留 docx 原有的逐行拆分）')
    parser.add_argument('--no-align', action='store_true', help='不对齐表格列宽')
    parser.add_argument('--prettier', action='store_true', help='处理后调用 Prettier')
    args = parser.parse_args()

    p = Path(args.path)
    if not p.exists():
        print(f'文件不存在：{p}', file=sys.stderr)
        sys.exit(1)

    process(
        p,
        merge_softbreaks_enabled=not args.no_merge_softbreaks,
        do_align=not args.no_align,
        use_prettier=args.prettier,
    )
    print(f'处理完成：{p}')


if __name__ == '__main__':
    main()