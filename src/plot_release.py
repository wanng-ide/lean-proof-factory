"""Generate six bilingual aggregate charts from statistics_release.py output. Optional dependency: Pillow>=10."""

import json, os
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont

DEST = Path(__file__).resolve().parents[1] / "docs/figures"
S = json.loads((DEST / "stats.json").read_text())
T = S["total"]
ROOTS = S["roots"]
NAVY = "#102F45"
INK = "#153748"
LIGHT = "#E6EDF0"
SUB = "#506C7B"
TEAL = "#047A73"
SEA = "#10A793"
BLUE = "#365EB7"
AMBER = "#C56C20"
PALE = "#F3F7F8"
WHITE = "#FFFFFF"
CS = [BLUE, TEAL, AMBER]
W, H = 1560, 708
SCALE = 2


def n(x):
    return round(SCALE * x)


def fontpath(v, choices):
    return os.environ.get(
        v, next((p for p in choices if Path(p).exists()), choices[-1])
    )


REG = fontpath(
    "PLOT_FONT",
    [
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "DejaVuSans.ttf",
    ],
)
BOLD = fontpath(
    "PLOT_BOLD",
    [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "DejaVuSans-Bold.ttf",
    ],
)
HAN = fontpath(
    "PLOT_CJK",
    [
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "NotoSansCJK-Regular.ttc",
    ],
)


@lru_cache(None)
def font(f, size):
    return ImageFont.truetype(f, n(size))


def box(x, y, w, h, c):
    d.rectangle((n(x), n(y), n(x + w) - 1, n(y + h) - 1), fill=c)


def text(x, y, s, sz=25, c=INK, b=False, align="left", limit=None):
    s = str(s)
    face = HAN if any("\u3400" <= i <= "\u9fff" for i in s) else BOLD if b else REG
    ft = font(face, sz)
    while limit and d.textlength(s, font=ft) > n(limit):
        sz -= 1
        ft = font(face, sz)
    bb = d.textbbox((0, 0), s, font=ft)
    left = (
        n(x)
        - bb[0]
        - int((bb[2] - bb[0]) * {"left": 0, "right": 1, "center": 0.5}[align])
    )
    top = n(y) - (bb[1] + bb[3]) // 2
    d.text((left, top), s, fill=c, font=ft)


def circle(x, y, r, c):
    d.ellipse((n(x - r), n(y - r), n(x + r), n(y + r)), fill=c)


def line(coords, c, w=2):
    d.line([(n(x), n(y)) for x, y in coords], fill=c, width=n(w), joint="curve")


def lang(c, e):
    return c if zh else e


def percent(x, total):
    value = 100 * x / total
    if value > 99.9 and x < total:
        return ">99.9%"
    return f"{value:.1f}%"


def start():
    global im, d
    im = Image.new("RGB", (n(W), n(H)), WHITE)
    d = ImageDraw.Draw(im)


def finish(k):
    im.resize((W, H), Image.Resampling.LANCZOS).save(
        DEST / (k + ("-zh" if zh else "") + ".png"), optimize=True
    )


def names():
    return {
        k: lang(c, e)
        for k, c, e in [
            ("whole", "整题", "Whole"),
            ("plan", "提示", "Plan"),
            ("repair", "修复", "Repair"),
            ("resume", "续写", "Resume"),
            ("discover", "桥接", "Discover"),
        ]
    }


def overview():
    start()
    for x, count, desc in [
        (64, T["rows"], lang("训练样本", "Training samples")),
        (565, T["parents"], lang("原始定理", "Source theorems")),
        (1066, T["complete"], lang("五类任务齐全的定理", "Theorems with all five tasks")),
    ]:
        if x > 64:
            box(x - 60, 48, 2, 116, LIGHT)
        text(x, 80, f"{count:,}", 76, NAVY, True)
        text(x, 151, desc, 29, SUB, True)
    box(64, 210, 1432, 2, LIGHT)
    text(64, 273, lang("按任务统计", "Samples by task"), 35, NAVY, True)
    text(694, 273, lang("样本数", "Samples"), 24, SUB, False, "right")
    text(823, 273, lang("占比", "Share"), 24, SUB, False, "right")
    for j, task in enumerate(["whole", "repair", "plan", "resume", "discover"]):
        value = T["tasks"][task]
        y = 355 + j * 73
        text(64, y, names()[task], 29, NAVY, True)
        box(222, y - 13, 340, 26, LIGHT)
        box(222, y - 13, 340 * value / T["parents"], 26, TEAL)
        text(694, y, f"{value:,}", 28, NAVY, True, "right")
        text(823, y, percent(value, T["rows"]), 27, SUB, False, "right")
    box(878, 257, 2, 396, LIGHT)
    text(935, 273, lang("按子集统计", "Samples by subset"), 35, NAVY, True)
    x = 935
    for group, color in zip(ROOTS.values(), CS):
        width = 561 * group["rows"] / T["rows"]
        box(x, 331, width, 48, color)
        x += width
    for x, label in [
        (1114, lang("定理数", "Theorems")),
        (1326, lang("样本数", "Samples")),
        (1496, lang("占比", "Share")),
    ]:
        text(x, 433, label, 24, SUB, False, "right")
    for j, (group, color) in enumerate(zip(ROOTS.values(), CS)):
        y = 497 + 73 * j
        circle(947, y, 10, color)
        text(1114, y, f"{group['parents']:,}", 28, NAVY, True, "right")
        text(1326, y, f"{group['rows']:,}", 28, NAVY, True, "right")
        text(1496, y, percent(group["rows"], T["rows"]), 27, SUB, False, "right")
    finish("overview")


def coverage():
    start()
    text(
        66,
        57,
        lang("各子集的任务覆盖率", "Task coverage by subset"),
        48,
        NAVY,
        True,
    )
    text(
        67,
        124,
        lang(
            "覆盖率表示有该类样本的定理占子集内全部定理的比例。",
            "Coverage is the percentage of theorems in each subset with a sample for the given task.",
        ),
        27,
        SUB,
    )
    seq = ["whole", "repair", "plan", "resume", "discover", "complete"]
    ax = 417
    cw = 182
    text(222, 205, lang("样本数", "Samples"), 24, SUB, True, "right")
    text(388, 205, lang("定理数", "Theorems"), 23, SUB, True, "right")
    for j, k in enumerate(seq):
        text(
            ax + cw * j + 88,
            205,
            names().get(k, lang("五类齐全", "All five")),
            25,
            NAVY,
            True,
            "center",
        )
    for i, group in enumerate([*ROOTS.values(), T]):
        y = 269 + i * 77 + (16 if group is T else 0)
        if group is T:
            box(66, y - 46, 1437, 2, LIGHT)
        else:
            circle(93, y, 9, CS[i])
        label = lang("合计", "Overall") if group is T else f"{group['rows']:,}"
        text(222, y, label, 26, NAVY, True, "right")
        text(388, y, f"{group['parents']:,}", 25, NAVY, True, "right")
        for j, k in enumerate(seq):
            val = group["complete"] if j == 5 else group["tasks"][k]
            p = val / group["parents"]
            x = ax + cw * j
            col = [int(240 - 233 * p), int(249 - 136 * p), int(249 - 139 * p)]
            box(x, y - 34, cw - 7, 68, tuple(col))
            text(
                x + 88,
                y,
                percent(val, group["parents"]),
                27,
                WHITE if p >= 0.68 else NAVY,
                True,
                "center",
            )
    text(
        66,
        584,
        lang("按每个定理覆盖的任务类型数分组", "Theorems by number of task types"),
        26,
        NAVY,
        True,
    )
    x = 67
    colors = [NAVY, TEAL, BLUE, AMBER]
    for j, k in enumerate(["5", "4", "3", "2"]):
        count = T["coverage"][k]
        wd = count / T["parents"] * 1435
        box(x, 618, wd, 20, colors[j])
        x += wd
        xx = 76 + 369 * j
        circle(xx, 672, 8, colors[j])
        text(
            xx + 20,
            672,
            lang(f"{k} 类   {count:,} 题", f"{k} tasks   {count:,}"),
            24,
            NAVY,
            True,
        )
    finish("coverage")


def length():
    start()
    text(
        66,
        58,
        lang(
            "不同证明长度下的续写与桥接覆盖率",
            "Continuation and bridge coverage by proof length",
        ),
        45,
        NAVY,
        True,
        limit=1430,
    )
    text(
        68,
        122,
        lang(
            "按完整证明的 UTF-8 字节数分组，计入缩进。各点表示组内有相应样本的定理占比。",
            "Proof length includes indentation and is measured in UTF-8 bytes. Coverage is calculated within each group.",
        ),
        26,
        SUB,
    )
    for j, (label, c) in enumerate(
        [(lang("续写", "Resume"), BLUE), (lang("桥接", "Discover"), TEAL)]
    ):
        x = 69 + 242 * j
        line([(x, 185), (x + 54, 185)], c, 5)
        circle(x + 27, 185, 9, c)
        text(x + 69, 185, label, 26, NAVY, True)
    text(
        1505,
        185,
        lang(
            f"中位数 {T['median']} 字节     P90 {T['p90']} 字节",
            f"Median {T['median']} bytes    /    P90 {T['p90']} bytes",
        ),
        24,
        SUB,
        True,
        "right",
    )
    for val in range(0, 101, 25):
        y = 565 - val * 3.15
        box(144, y, 1356, 2, LIGHT)
        text(122, y, f"{val}%", 21, SUB, False, "right")
    for j, k in enumerate(["resume", "discover"]):
        col = (BLUE, TEAL)[j]
        pts = [
            (217 + i * 199, 565 - 315 * v["tasks"][k] / v["parents"])
            for i, v in enumerate(S["by_length"])
        ]
        line(pts, col, 5)
        for (x, y), v in zip(pts, S["by_length"]):
            high = v["tasks"][k] >= v["tasks"]["discover" if not j else "resume"]
            circle(x, y, 11, WHITE)
            circle(x, y, 8, col)
            text(
                x,
                y + (-26 if high else 29),
                percent(v["tasks"][k], v["parents"]),
                23,
                col,
                True,
                "center",
            )
    text(46, 617, lang("字节", "Bytes"), 21, SUB, True)
    text(46, 662, lang("定理数", "Theorems"), 21, SUB, True)
    for i, v in enumerate(S["by_length"]):
        x = 217 + i * 199
        text(
            x,
            617,
            ["1–32", "33–64", "65–128", "129–256", "257–512", "513–1,024", ">1,024"][i],
            23,
            NAVY,
            True,
            "center",
        )
        text(x, 662, f"{v['parents']:,}", 23, SUB, False, "center")
    finish("length")


if __name__ == "__main__":
    for zh in (False, True):
        overview()
        coverage()
        length()
