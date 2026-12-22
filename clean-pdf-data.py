import re, sys

def clean(path):
    s = open(path, encoding='utf-8').read()

    # 删除 PDF 页眉页脚噪声
    noise = [
        r'ID：[A-Za-z0-9]+',
        r'简历下载于：.*',
        r'扫码与人才极速沟通',
        r'支持:\s*微信\s*智联App',
        r'点击此处在电脑端查看简历',
        r'点击此处联系候选人',
    ]
    for p in noise:
        s = re.sub(p, '', s)

    # 章节标题加 ##
    for h in ['基本信息', '求职意向', '工作经历', '项目经历', '教育经历', '自我评价']:
        s = re.sub(rf'^{h}$', f'## {h}', s, flags=re.M)

    # 压缩多余空行
    s = re.sub(r'\n{3,}', '\n\n', s)

    open(path, 'w', encoding='utf-8').write(s.strip() + '\n')

clean(sys.argv[1])