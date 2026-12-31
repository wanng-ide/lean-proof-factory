"""Draw bilingual v0.2.0 release charts. Requires Pillow and Latin and Chinese fonts."""
from pathlib import Path
from functools import lru_cache
import json
import os
from PIL import Image, ImageDraw, ImageFont

fig = Path(__file__).resolve().parents[1] / 'docs' / 'figures'
m = json.loads((fig / 'stats.json').read_bytes())
flow = json.loads((fig / 'production.json').read_bytes())
navy, muted, aqua, blue = '#102D41', '#435D71', '#00786F', '#2859B7'
bg, light, white, green = '#F2F6F8', '#E4EDF2', '#ffffff', '#D5F3EA'


@lru_cache(None)
def font(zh, size, bold):
    if zh:
        choices = [os.getenv('CJK_FONT', ''), '/System/Library/Fonts/STHeiti ' +
                   ('Medium' if bold else 'Light') + '.ttc',
                   '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']
    else:
        choices = ['/System/Library/Fonts/Supplemental/Arial' +
                   (' Bold' if bold else '') + '.ttf',
                   '/usr/share/fonts/truetype/dejavu/DejaVuSans' +
                   ('-Bold' if bold else '') + '.ttf']
    return ImageFont.truetype(next(p for p in choices if Path(p).is_file()), size)


def draw(zh):
    def tr(en, cn):
        return cn if zh else en

    def label(x, y, text, size, em=False, color=navy, width=None, anchor='lm'):
        cn = any('\u4e00' <= i <= '\u9fff' for i in text)
        while width and d.textlength(text, font=font(cn, size, em)) > width:
            size -= 1
        assert size >= 18
        d.text((x, y), text, font=font(cn, size, em), fill=color, anchor=anchor)

    def canvas(title, height):
        nonlocal im, d
        im = Image.new('RGB', (1680, height), bg)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((54, 48, 68, 94), 6, fill=aqua)
        label(91, 70, title, 46, True, width=1260)
        label(1624, 70, m['version'], 29, True, muted, anchor='rm')

    def save(name):
        im.save(fig / (name + tr('', '-zh') + '.png'), optimize=True)

    def bar(x, y, w, frac, color):
        d.rounded_rectangle((x, y - 14, x + w, y + 14), 9, fill=light)
        n = max(2, int(w * frac))
        d.rounded_rectangle((x, y - 14, x + n, y + 14), min(9, n // 2), fill=color)

    im = d = None
    canvas(tr('Training samples and theorem coverage', '训练样本与定理覆盖'), 862)
    for x, key, title in [(60, 'samples', tr('Training samples', '训练样本')),
                          (590, 'parents', tr('Source theorems', '来源定理')),
                          (1120, 'complete', tr('Theorems with all five tasks', '五类齐全的定理'))]:
        label(x, 160, f"{m[key]:,}", 58, True, aqua if x == 60 else navy)
        label(x, 218, title, 27, False, muted)

    def panel(x, title, items, total, color):
        d.rounded_rectangle((x, 275, x + 770, 775), 22, fill=white)
        label(x + 33, 333, title, 32, True)
        for j, (text, n) in enumerate(items):
            y = 420 + j * (74 if len(items) == 5 else 94)
            label(x + 33, y, text, 26, width=188)
            bar(x + 232, y, 254, n / max(v for _, v in items), color)
            label(x + 630, y, f'{n:,}', 26, True, anchor='rm')
            label(x + 740, y, f'{n / total:.1%}', 23, False, muted, anchor='rm')

    panel(50, tr('Samples by task', '各类任务的样本量'),
          [(tr(a, b), m['tasks'][a]) for a, b in [
              ('whole', '整题证明'), ('repair', '错误修复'), ('plan', '引理提示'),
              ('discover', '桥接引理'), ('resume', '证明续写')]], m['samples'], aqua)
    panel(860, tr('Theorems by number of tasks', '按可用任务数统计定理'),
          [(tr(k + ' tasks', k + ' 类任务'), m['coverage'][k]) for k in '5432'], m['parents'], blue)
    label(56, 819, tr('Every theorem has a whole proof. Multiple tasks can share the same proof.',
                       '每道定理都有整题证明。不同任务可以复用同一份证明。'), 24, color=muted)
    save('coverage')

    canvas(tr('From a Lean proof to a training sample', '从 Lean 证明到训练样本'), 786)
    stages = [('Pin sources', '固定源码版本', 'Lock commits and imports', '固定提交与依赖版本', 'Read the declaration', '读取定理与证明边界'),
              ('Build tasks', '构造任务', 'Capture goals and hints', '采集目标与候选引理', 'Build up to five prompts', '构造至多五种任务'),
              ('Check in Lean', '交给 Lean 验证', 'Reconstruct the proof', '重建整题证明', 'Check type and axioms', '检查命题类型与公理'),
              ('Package samples', '筛选与打包', 'Filter and deduplicate', '过滤风险与重复样本', 'Link evidence and credits', '关联验证记录与署名')]
    for i, (a, b, c, e, f, g) in enumerate(stages):
        x = 49 + 403 * i
        d.rounded_rectangle((x, 146, x + 367, 430), 22, fill=white)
        label(x + 25, 196, f'0{i+1}', 27, True, aqua)
        label(x + 25, 261, tr(a, b), 33, True, width=318)
        label(x + 25, 336, tr(c, e), 25, color=muted, width=318)
        label(x + 25, 380, tr(f, g), 25, color=muted, width=318)
        if i < 3:
            d.polygon([(x+379, 275), (x+395, 289), (x+379, 303)], fill=aqua)
    d.rounded_rectangle((49, 476, 1625, 729), 22, fill=navy)
    label(81, 532, tr('Sample counts at integration', '合并阶段的样本留存'), 31, True, white)
    for j, (t, n) in enumerate([(tr('Input', '合并前'), flow['raw']),
                                (tr('After screening', '质量筛选后'), flow['raw'] - sum(flow['primary_exclusions'].values())),
                                (tr('With whole proof', '有配套整题证明'), m['samples'] + 30),
                                (tr('After deduplication', '跨机器去重后'), m['samples'])]):
        x = 81 + 390 * j
        label(x, 610, f'{n:,}', 45, True, '#68E3BC' if j == 3 else white)
        label(x, 677, t, 25, color='#C7DCE7')
    save('pipeline')

    canvas(tr('How large is a training sample?', '单条训练样本有多大？'), 684)
    label(56, 135, tr('Uncompressed JSONL size in KiB, including the ID, messages and line ending.',
                      '按未压缩 JSONL 的字节数统计，包含样本 ID、消息和行尾换行符。'), 25, color=muted)
    hist = m['sample_bytes_upper_power_of_two']
    bins = [sum(hist[str(k)] for k in group) for group in ((10, 11), (12,), (13,), (14,), (15,), (16,), (17,18,19))]
    assert sum(bins) == m['samples']
    d.rounded_rectangle((48, 191, 1630, 633), 24, fill=white)
    for i, (title, n) in enumerate(zip(['≤ 2', '2–4', '4–8', '8–16', '16–32', '32–64', '> 64'], bins)):
        x = 176 + i * 219
        y = 537 - max(5, round(255 * n / max(bins)))
        d.rounded_rectangle((x-65, y, x+65, 537), 4, fill=aqua if i in (2,3) else blue)
        label(x, y - 35, f'{n:,}', 28, True, anchor='mm')
        label(x, 582, title, 26, color=muted, anchor='mm')
    save('length')


if __name__ == '__main__':
    for language in (False, True):
        draw(language)
