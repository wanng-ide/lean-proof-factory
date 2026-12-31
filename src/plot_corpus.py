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

    from plot_pipeline import render
    render(fig, m, flow, font, zh)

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
