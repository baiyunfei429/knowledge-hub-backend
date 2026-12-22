import re, sys

def clean(path):
    s = open(path, encoding='utf-8').read()
    s = s.replace('\\n', '\n')
    # 幻灯片标题独立成行，前后加空行
    s = re.sub(r'(## 幻灯片 \d+)', r'\n\1\n', s)
    # 中文编号列表前加空行，保证 Prettier 能识别
    s = re.sub(r'\n(\d+、)', r'\n\n\1', s)
    # 压缩多余空行
    s = re.sub(r'\n{3,}', '\n\n', s)
    open(path, 'w', encoding='utf-8').write(s.strip() + '\n')

clean(sys.argv[1])