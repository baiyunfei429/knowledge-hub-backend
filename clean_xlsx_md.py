#!/usr/bin/env python3
"""
clean_xlsx_md.py — 清理 xlsx 导出的 Markdown 表格

修复：
1. 字面量 \n 还原为真实换行（关键：否则整个表格是一行）
2. 把混进表格单元格的标题（如 `## 考勤表`）拆出来单独成标题
3. 去掉表格行首多余空格，让 | 顶格
4. 清理 ISO 时间戳（2019-03-01T00:00:00.000Z → 2019-03-01）
5. 修复列数不一致的行（补齐或截断）
6. 对齐表格列宽
7. 可选调用 Prettier

用法：
    python3 clean_xlsx_md.py 考勤表.md
    python3 clean_xlsx_md.py 考勤表.md --no-align
    python3 clean_xlsx_md.py 考勤表.md --prettier
"""

import re
import sys
import argparse
from pathlib import Path

ISO_TS_RE = re.compile(r'T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z')
HEADING_IN_CELL_RE = re.compile(r'^(#{1,6}\s+.*?)$')


def restore_literal_newlines(text: str) -> str:
    """把字面量 \\n 还原成真实换行（关键修复）"""
    return text.replace('\\n', '\n')


def clean_iso_timestamps(text: str) -> str:
    return ISO_TS_RE.sub('', text)


def split_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith('|'):
        s = s[1:]
    if s.endswith('|'):
        s = s[:-1]
    return [c.strip() for c in s.split('|')]


def extract_heading_from_table(text: str) -> str:
    """把 `## 考勤表` 从表格单元格里拆出来单独成行"""
    lines = text.splitlines()
    out = []
    for line in lines:
        stripped = line.strip()
        if '|' in stripped:
            cells = split_row(stripped)
            if cells and HEADING_IN_CELL_RE.match(cells[0]):
                heading = cells[0].strip()
                out.append(heading)
                out.append('')
                rest = cells[1:]
                if rest:
                    out.append('| ' + ' | '.join(rest) + ' |')
                continue
        out.append(line)
    return '\n'.join(out)


def normalize_table_lines(text: str) -> list[str]:
    """去掉表格行首空格，保证 | 顶格"""
    out = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith('|') and stripped.endswith('|'):
            out.append(stripped)
        else:
            out.append(line)
    return out


def fix_column_count(lines: list[str]) -> list[str]:
    """让表头、分隔行、数据行列数一致"""
    out = []
    expected = None
    in_table = False

    for line in lines:
        stripped = line.strip()
        if not stripped.startswith('|'):
            if in_table:
                in_table = False
                expected = None
            out.append(line)
            continue

        cells = split_row(stripped)
        if not in_table:
            expected = len(cells)
            in_table = True
            out.append('| ' + ' | '.join(cells) + ' |')
            continue

        # 分隔行
        if all(re.fullmatch(r':?-{3,}:?', c) for c in cells if c):
            cells = ['---'] * expected
            out.append('| ' + ' | '.join(cells) + ' |')
            continue

        if len(cells) < expected:
            cells += [''] * (expected - len(cells))
        elif len(cells) > expected:
            cells = cells[:expected]
        out.append('| ' + ' | '.join(cells) + ' |')

    return out


def align_tables(lines: list[str]) -> list[str]:
    """按列宽对齐表格（中文按 2 宽度估算）"""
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


def process(path: Path, do_align: bool = True, use_prettier: bool = False):
    text = path.read_text(encoding='utf-8')

    # 关键顺序：先还原字面量换行，再处理其他
    text = restore_literal_newlines(text)
    text = clean_iso_timestamps(text)
    text = extract_heading_from_table(text)
    lines = normalize_table_lines(text)
    lines = fix_column_count(lines)
    if do_align:
        lines = align_tables(lines)

    text = '\n'.join(lines).rstrip() + '\n'
    path.write_text(text, encoding='utf-8')

    if use_prettier:
        import subprocess
        try:
            subprocess.run(['npx', 'prettier', '--write', str(path)], check=True)
        except FileNotFoundError:
            print('未找到 npx，跳过 Prettier', file=sys.stderr)
        except subprocess.CalledProcessError as e:
            print(f'Prettier 执行失败：{e}', file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description='清理 xlsx 导出的 Markdown 表格')
    parser.add_argument('path', help='待处理的 .md 文件')
    parser.add_argument('--no-align', action='store_true', help='不对齐表格列宽')
    parser.add_argument('--prettier', action='store_true', help='处理后调用 Prettier')
    args = parser.parse_args()

    p = Path(args.path)
    if not p.exists():
        print(f'文件不存在：{p}', file=sys.stderr)
        sys.exit(1)

    process(p, do_align=not args.no_align, use_prettier=args.prettier)
    print(f'处理完成：{p}')


if __name__ == '__main__':
    main()