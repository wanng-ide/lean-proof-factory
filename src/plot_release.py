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
W, H = 1560, 884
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


def start(i, topic):
    global im, d
    im = Image.new("RGB", (n(W), n(H)), WHITE)
    d = ImageDraw.Draw(im)
    box(0, 0, 16, H, TEAL)
    box(64, 81, 1446, 2, LIGHT)
    text(66, 45, "LEAN PROOF CORPUS", 24, TEAL, True)
    text(377, 45, "/    v0.1.0", 23, SUB, True)
    text(1508, 45, f"0{i}   /   {topic}", 23, SUB, True, "right")
    box(64, 807, 1446, 2, LIGHT)
    text(66, 845, "PIN Team     /     Junjie Wang   ·   Yuhan Sun", 21, SUB, True)
    text(1508, 845, "github.com/wanng-ide/lean-proof-factory", 21, SUB, False, "right")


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
    start(1, lang("首版数据概览", "RELEASE OVERVIEW"))
    text(63, 166, f"{T['rows'] / 1000:.0f}K", 91, NAVY, True)
    text(
        68,
        244,
        lang("训练示范  ·  75,116 行", "Training examples  /  75,116 rows"),
        27,
        SUB,
        True,
    )
    for x, count, desc in [
        (665, T["parents"], lang("父定理", "Parent theorems")),
        (1110, T["complete"], lang("五类齐全的父定理", "Parents with all five tasks")),
    ]:
        box(x - 52, 131, 2, 119, LIGHT)
        text(x, 172, f"{count:,}", 68, TEAL, True)
        text(x, 244, desc, 27, SUB, True)
    box(63, 301, 1446, 2, LIGHT)
    text(69, 360, lang("五类任务", "Examples by task"), 33, NAVY, True)
    text(830, 360, lang("行数  /  占比", "Rows  /  Share"), 23, SUB, False, "right")
    for j, task in enumerate(["whole", "repair", "plan", "resume", "discover"]):
        value = T["tasks"][task]
        y = 439 + j * 72
        text(69, y, names()[task], 29, NAVY, True)
        box(215, y - 13, 360 * value / T["parents"], 26, TEAL)
        text(700, y, f"{value:,}", 28, NAVY, True, "right")
        text(830, y, percent(value, T["rows"]), 27, SUB, False, "right")
    box(882, 350, 2, 394, LIGHT)
    text(938, 360, lang("三个来源子集", "Source subsets"), 33, NAVY, True)
    x = 1214
    y = 516
    r = 112
    angle = -90
    for name, c in zip(ROOTS, CS):
        end = angle + 360 * ROOTS[name]["rows"] / T["rows"]
        d.pieslice(
            (n(x - r), n(y - r), n(x + r), n(y + r)),
            start=angle,
            end=end,
            fill=c,
            outline=WHITE,
            width=n(3),
        )
        angle = end
    circle(x, y, 75, WHITE)
    text(x, y - 10, "3", 54, NAVY, True, "center")
    text(x, y + 31, lang("子集", "subsets"), 21, SUB, False, "center")
    for j, (name, c) in enumerate(zip(ROOTS, CS)):
        value = ROOTS[name]["rows"]
        y = 661 + 44 * j
        circle(948, y, 9, c)
        text(974, y, name, 25, NAVY, True)
        text(1363, y, f"{value:,}", 26, NAVY, True, "right")
        text(1506, y, percent(value, T["rows"]), 25, SUB, False, "right")
    finish("overview")


def coverage():
    start(2, lang("父题覆盖率", "PARENT COVERAGE"))
    text(
        66,
        151,
        lang("每个子集能提供哪些任务？", "Which tasks are available for each theorem?"),
        48,
        NAVY,
        True,
    )
    text(
        67,
        218,
        lang(
            "每格以该行的父定理总数为分母。同一父题可有多种任务。",
            "Each percentage uses the parents in that row. A parent can have several tasks.",
        ),
        27,
        SUB,
    )
    seq = ["whole", "repair", "plan", "resume", "discover", "complete"]
    ax = 417
    cw = 182
    text(68, 299, lang("来源子集", "Source subset"), 24, SUB, True)
    text(388, 299, lang("父题", "Parents"), 23, SUB, True, "right")
    for j, k in enumerate(seq):
        text(
            ax + cw * j + 88,
            299,
            names().get(k, lang("五类齐全", "All five")),
            25,
            NAVY,
            True,
            "center",
        )
    for i, (name, group) in enumerate([*ROOTS.items(), (lang("全部", "Overall"), T)]):
        y = 363 + i * 77 + (16 if i == 3 else 0)
        if i == 3:
            box(66, y - 46, 1437, 2, LIGHT)
        else:
            circle(76, y, 8, CS[i])
        text(99 if i < 3 else 68, y, name, 26, NAVY, True)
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
        678,
        lang("按每题可用任务数分组", "Parents by number of available tasks"),
        26,
        NAVY,
        True,
    )
    x = 67
    colors = [NAVY, TEAL, BLUE, AMBER]
    for j, k in enumerate(["5", "4", "3", "2"]):
        count = T["coverage"][k]
        wd = count / T["parents"] * 1435
        box(x, 712, wd, 20, colors[j])
        x += wd
        xx = 76 + 369 * j
        circle(xx, 766, 8, colors[j])
        text(
            xx + 20,
            766,
            lang(f"{k} 类   {count:,} 题", f"{k} tasks   {count:,}"),
            24,
            NAVY,
            True,
        )
    finish("coverage")


def length():
    start(3, lang("证明长度", "PROOF LENGTH"))
    text(
        66,
        148,
        lang(
            "长证明更常有可用的续写与桥接任务",
            "Longer proofs more often yield continuation and bridge tasks",
        ),
        45,
        NAVY,
        True,
        limit=1430,
    )
    text(
        68,
        212,
        lang(
            "按整题答案的 UTF-8 字节数分组，保留缩进。各点表示组内父题覆盖率。",
            "Buckets use UTF-8 bytes in the whole answer, including indentation. Rates are per parent.",
        ),
        26,
        SUB,
    )
    for j, (label, c) in enumerate(
        [(lang("续写", "Resume"), BLUE), (lang("桥接", "Discover"), TEAL)]
    ):
        x = 69 + 242 * j
        line([(x, 275), (x + 54, 275)], c, 5)
        circle(x + 27, 275, 9, c)
        text(x + 69, 275, label, 26, NAVY, True)
    text(
        1505,
        275,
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
        y = 655 - val * 3.15
        box(144, y, 1356, 2, LIGHT)
        text(122, y, f"{val}%", 21, SUB, False, "right")
    for j, k in enumerate(["resume", "discover"]):
        col = (BLUE, TEAL)[j]
        pts = [
            (217 + i * 199, 655 - 315 * v["tasks"][k] / v["parents"])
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
    text(66, 707, lang("字节", "Bytes"), 21, SUB, True)
    text(66, 752, lang("父题", "Parents"), 21, SUB, True)
    for i, v in enumerate(S["by_length"]):
        x = 217 + i * 199
        text(
            x,
            707,
            ["1–32", "33–64", "65–128", "129–256", "257–512", "513–1,024", ">1,024"][i],
            23,
            NAVY,
            True,
            "center",
        )
        text(x, 752, f"{v['parents']:,}", 23, SUB, False, "center")
    finish("length")


if __name__ == "__main__":
    for zh in (False, True):
        overview()
        coverage()
        length()
