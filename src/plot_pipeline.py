"""Render both production diagrams using only the release's aggregate counts."""
from PIL import Image, ImageDraw


def render(fig, stats, flow, font, zh):
    def tr(en, cn):
        return cn if zh else en

    bg = '#FFFFFF'
    navy, ink, muted = '#102F45', '#12384F', '#405F74'
    teal, blue = '#006E68', '#2355AC'
    gray, sea, sky, link = '#EEF4F7', '#DCF3ED', '#EAF0FD', '#608096'
    im = Image.new('RGB', (1680, 1420), bg)
    d = ImageDraw.Draw(im)
    a, b = 48, 1632

    def text(x, y, msg, size, width, color=ink, bold=False, anchor='lm'):
        use_cjk = any('\u4e00' <= c <= '\u9fff' for c in msg)
        while size >= 22:
            ft = font(use_cjk, size, bold)
            if d.textlength(msg, font=ft) <= width:
                d.text((x, y), msg, fill=color, font=ft, anchor=anchor)
                return
            size -= 1
        raise ValueError(f'Label too wide for {width}px: {msg}')

    def box(x, y, w, h, fill):
        d.rounded_rectangle((x, y, x+w, y+h), 16, fill)

    def down(x, y, end):
        d.line((x, y, x, end-10), fill=link, width=4)
        d.polygon([(x-10, end-15), (x+10, end-15), (x, end)], fill=link)

    def across(x, y):
        d.line((x+3, y, x+25, y), fill=link, width=4)
        d.polygon([(x+20, y-9), (x+20, y+9), (x+35, y)], fill=link)

    assert stats['version'] == flow['version']
    assert sum(stats['tasks'].values()) == stats['samples'] == flow['samples']
    assert stats['parents'] == stats['tasks']['whole']
    raw = flow['raw']
    assert sum(flow['merge_by_task'].values()) == raw
    assert all(flow['merge_by_task'][k] >= v for k, v in stats['tasks'].items())
    filtered = raw - sum(flow['primary_exclusions'].values())
    paired = filtered - flow['secondary_exclusions']['no_whole']
    duplicates = sum(flow['secondary_exclusions'].values()) - (filtered-paired)
    assert paired - duplicates == stats['samples']
    assert raw - stats['samples'] == flow['excluded']
    text(a, 62, tr('From Lean source to training samples', '从 Lean 源码到训练样本'),
         50, 1140, navy, True)
    text(b, 62, 'Python + Lean 4   /   '+stats['version'], 29, 422, teal, True, 'rm')

    stages = [
        (gray, muted, 'Pin the environment', '锁定环境',
         'Source and dependencies', '固定源码与依赖版本', 'Compile modules in import order', '按导入顺序编译模块'),
        (sky, blue, 'Run the proof in Lean', '执行原证明',
         'Proof boundaries and goals', '提取证明边界与目标', 'Record states and lemma signatures', '记录证明状态与引理签名'),
        (sea, teal, 'Select theorems', '筛选定理',
         'Eligible declarations', '保留可用的公开声明', 'Check dependencies and held-out data', '核对依赖，排查留出集重叠'),
    ]
    for j, (fill, tint, t, tc, u, uc, v, vc) in enumerate(stages):
        x = a + j*541
        box(x, 118, 502, 176, fill)
        text(x+24, 157, f'0{j+1}   '+tr(t, tc), 27, 454, tint, True)
        text(x+24, 207, tr(u, uc), 34, 454, navy, True)
        text(x+24, 258, tr(v, vc), 26, 454, muted)
        if j < 2:
            across(x+502, 206)
    down(1381, 294, 331)
    box(a, 333, b-a, 83, navy)
    text(76, 374, tr('04   Python builds up to five tasks per theorem', '04   Python 为每个定理构造至多五类任务'),
         34, 1030, bg, True)
    text(1602, 374, tr('Counts entering the merge', '下列数字为各类进入合并的样本数'),
         26, 478, '#ABE8DD', False, 'rm')

    tasks = [
        ('whole', 'Full proof', '整题证明', 'Fill the proof hole', '补全整段证明'),
        ('plan', 'Lemma hints', '引理提示', 'Use a signature', '参考签名写出证明'),
        ('resume', 'Continuation', '证明续写', 'Finish a valid prefix', '从当前目标续写'),
        ('repair', 'Error repair', '错误修复', 'Fix a failing proof', '根据首条报错修正'),
        ('discover', 'Bridge lemma', '中间引理', 'Prove it and use it', '证明并使用新引理'),
    ]
    for j, (k, t, tc, hint, hc) in enumerate(tasks):
        x = 48 + 321*j
        mid = x + 150
        down(mid, 416, 451)
        box(x, 453, 300, 201, gray)
        text(mid, 487, k, 29, 266, teal, True, 'mm')
        text(mid, 533, tr(t, tc), 30, 270, navy, True, 'mm')
        text(mid, 575, tr(hint, hc), 25, 270, muted, False, 'mm')
        text(mid, 619, f"{flow['merge_by_task'][k]:,}", 33, 265, teal, True, 'mm')
        down(mid, 654, 690)

    box(a, 692, b-a, 168, sky)
    text(76, 732, tr('05   Replay the complete proof in Lean', '05   在原定理声明前的环境中，用 Lean 重放整题证明'),
         33, 1340, blue, True)
    text(76, 782, tr('Check the theorem type, allowed axioms and open goals. Keep at most one answer per task and theorem.',
                     '检查命题类型、允许的公理和未完成目标。同一定理的每类任务至多保留一个答案。'), 27, 1520)
    text(76, 824, tr('Match the prefix state, reproduce the first error and check that the continuation uses the bridge lemma.',
                     '续写核对前缀状态，修复复现首条诊断，中间引理须在后续证明中实际使用。'), 27, 1520)
    down(299, 860, 895)
    box(a, 897, b-a, 80, '#133D4A')
    text(76, 937, tr('Verified samples entering the merge', '汇总已通过 Lean 重验的分片样本'), 32, 1080, bg, True)
    text(1602, 937, f'{raw:,}', 41, 400, '#A2EBDC', True, 'rm')
    down(299, 977, 1011)
    steps = [
        ('Quality screening', '质量筛选', filtered, f'Remove {raw-filtered:,} flagged samples',
         f'移除 {raw-filtered:,} 条有复制或来源风险的样本'),
        ('Require a full proof', '关联整题证明', paired, f'Remove {filtered-paired:,} without a full proof',
         f'排除 {filtered-paired:,} 条缺少配套整题的样本'),
        ('Cross-host deduplication', '跨机器去重', paired-duplicates, f'Remove {duplicates:,} conflicting samples',
         f'按声明和类型指纹移除 {duplicates:,} 条冲突样本'),
    ]
    for j, (en, cn, count, reason, why) in enumerate(steps):
        x = a + j*541
        box(x, 1013, 502, 175, sea)
        text(x+24, 1052, f'0{j+6}   '+tr(en, cn), 28, 454, teal, True)
        text(x+24, 1105, f'{count:,}', 42, 454, navy, True)
        text(x+24, 1154, tr(reason, why), 26, 454, muted)
        if j < 2:
            across(x+502, 1102)
    down(1381, 1188, 1223)
    box(a, 1225, b-a, 151, navy)
    n, p, s = stats['samples'], stats['parents'], len(stats['by_subset'])
    text(78, 1274, tr(f'{n:,} training samples', f'{n:,} 条训练样本'), 42, 805, bg, True)
    text(1600, 1274, tr(f'{p:,} theorems   /   {s} subsets', f'{p:,} 个定理   /   {s} 个子集'),
         30, 726, bg, True, 'rm')
    text(78, 1333, tr('Match each sample in data/ to its source and verification record in provenance/ by ID.',
                       '按样本 ID 将 data/ 中的对话与 provenance/ 中的来源及验证记录一一对应。'),
         28, 1510, '#ABE8DD')
    # Preserve the flat palette and keep both diagrams within the repository size limit.
    im = im.quantize(colors=192, dither=Image.Dither.NONE)
    im.save(fig / ('pipeline-zh.png' if zh else 'pipeline.png'), optimize=True)


if __name__ == '__main__':
    from plot_corpus import fig, m, flow, font
    for language in (False, True):
        render(fig, m, flow, font, language)
