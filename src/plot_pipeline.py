"""Draw the two v0.1.0 process diagrams from the aggregate production record."""

import json
from PIL import Image, ImageDraw
import plot_release as p
from plot_release import text, box, line, n, lang, TEAL, NAVY, WHITE, BLUE, SUB

DATA = json.loads((p.DEST / "production.json").read_text())
T = DATA["totals"]
A = DATA["answer_origin"]
W, H = 1560, 1208
SEA = "#DBF3EE"
SKY = "#EAF0FD"
GRAY = "#EFF4F7"
LINK = "#65889A"


def arrow(x, y, xx, yy):
    line([(x, y), (xx, yy)], LINK, 3)
    if x == xx:
        a = [(x, yy), (x - 8, yy - 13), (x + 8, yy - 13)]
    else:
        a = [(xx, y), (xx - 13, y - 8), (xx - 13, y + 8)]
    p.d.polygon([(n(i), n(j)) for i, j in a], LINK)


def tile(x, y, w, h, fill):
    p.d.rounded_rectangle([n(x), n(y), n(x + w), n(y + h)], radius=n(13), fill=fill)


def col(x, y, title, body, detail, c=TEAL):
    tile(x, y, 450, 165, SKY if c == BLUE else SEA if c == TEAL else GRAY)
    text(x + 26, y + 36, title, 25, c, True, limit=398)
    text(x + 26, y + 85, body, 36, NAVY, True, limit=398)
    text(x + 26, y + 132, detail, 23, SUB, limit=398)


def diagram(zh):
    p.zh = zh
    p.im = Image.new("RGB", (n(W), n(H)), WHITE)
    p.d = ImageDraw.Draw(p.im)
    f = lang
    text(
        64,
        54,
        f("从 Lean 源码到训练示范", "From Lean source to training examples"),
        49,
        NAVY,
        True,
        limit=962,
    )
    text(1496, 55, "PYTHON   +   LEAN 4", 26, TEAL, True, "right")
    col(
        64,
        117,
        f("01   固定源码版本", "01   Lock the source revision"),
        f(f"{DATA['modules']:,} 个模块", f"{DATA['modules']:,} modules"),
        f("固定工具链，按依赖顺序编译", "Build imports in dependency order"),
        NAVY,
    )
    col(
        555,
        117,
        f("02   Lean 解析与执行", "02   Lean parses and elaborates"),
        f(f"{DATA['scanned']:,} 个声明", f"{DATA['scanned']:,} declarations"),
        f("提取边界、目标、引理与证明项", "Extract goals, lemmas and proof terms"),
        BLUE,
    )
    col(
        1046,
        117,
        f("03   筛选父定理", "03   Screen parent theorems"),
        f(
            f"{DATA['candidate_parents']:,} 个候选父题",
            f"{DATA['candidate_parents']:,} parents",
        ),
        f("检查私有声明、留出集与依赖", "Filter private names and held-out facts"),
    )
    for x in (520, 1011):
        arrow(x, 199, x + 29, 199)
    arrow(1271, 285, 1271, 321)
    tile(64, 324, 1432, 80, NAVY)
    text(
        92,
        364,
        f(
            "04   Python 按规则构造五类任务",
            "04   Python constructs five tasks using rules",
        ),
        31,
        WHITE,
        True,
        limit=940,
    )
    text(
        1465,
        364,
        f(f"{T['attempted']:,} 个候选答案", f"{T['attempted']:,} candidates"),
        30,
        "#A3E9D6",
        True,
        "right",
    )
    actions = [
        ("whole", "整题证明", "保留上游原解", "Reuse the full proof"),
        ("plan", "引理提示", "附上用过的引理签名", "Add used signatures"),
        ("resume", "局部续写", "按真实目标切分证明", "Split at a live goal"),
        ("repair", "首错修复", "注入错误并复现首错", "Reproduce a failure"),
        ("discover", "中间命题", "构造并使用 have", "Prove and use a lemma"),
    ]
    for i, (key, title, desc, label) in enumerate(actions):
        x = 64 + i * 290
        mid = x + 136
        arrow(mid, 405, mid, 435)
        tile(x, 439, 272, 150, GRAY)
        text(
            mid,
            473,
            f(title + " · " + key, key.capitalize()),
            24,
            NAVY,
            True,
            "center",
            245,
        )
        text(mid, 518, f(desc, label), 22, SUB, False, "center", 245)
        text(mid, 561, f"{DATA['tasks'][key]['attempted']:,}", 28, TEAL, True, "center")
        arrow(mid, 592, mid, 621)
    tile(64, 625, 1432, 127, SKY)
    text(
        92,
        666,
        f(
            "05   Lean 从声明前的环境重放完整证明",
            "05   Lean replays the proof from the pre-declaration state",
        ),
        30,
        BLUE,
        True,
        limit=954,
    )
    text(
        1466,
        666,
        f(f"{T['passed']:,} 条通过", f"{T['passed']:,} passed"),
        33,
        BLUE,
        True,
        "right",
    )
    text(
        92,
        718,
        f(
            "检查类型、公理与未完成目标。续写核对状态，修复复现诊断，桥接检查中间命题确实被使用。",
            "Check types, axioms and open goals. Match the saved goal, reproduce the diagnostic or verify use of the bridge.",
        ),
        24,
        NAVY,
        False,
        limit=1372,
    )
    arrow(289, 754, 289, 791)
    col(
        64,
        795,
        f("06   同题同类最多选一条", "06   Select one per parent and task"),
        f"{T['selected']:,}",
        f("保留通过检查的候选", "Keep qualifying examples"),
    )
    col(
        555,
        795,
        f("07   跨模块去重", "07   Deduplicate across modules"),
        f"{T['deduplicated']:,}",
        f("对照声明名、题面和目标类型", "Compare names, statements and types"),
    )
    col(
        1046,
        795,
        f("08   核对来源与分发范围", "08   Review source scope"),
        f"{T['in_release']:,}",
        f(
            f"暂缓 {DATA['held_rows']:,} 条，按来源拆分",
            f"Hold {DATA['held_rows']:,} rows and split by source",
        ),
    )
    for x in (520, 1011):
        arrow(x, 878, x + 29, 878)
    arrow(1271, 962, 1271, 994)
    tile(64, 998, 1432, 162, "#113C48")
    text(
        94,
        1044,
        f(
            f"{T['in_release']:,} 条训练示范",
            f"{T['in_release']:,} training examples",
        ),
        36,
        WHITE,
        True,
        limit=804,
    )
    text(
        1466,
        1044,
        f(
            f"{DATA['release_parents']:,} 个父题    /    3 个子集",
            f"{DATA['release_parents']:,} parents    /    3 subsets",
        ),
        27,
        WHITE,
        True,
        "right",
    )
    a, b = A["identical_to_source"], A["rewritten_bridge"]
    text(
        94,
        1107,
        f(
            f"{a:,} 条拼回上游原证明     +     {b:,} 条规则改写的桥接证明",
            f"{a:,} recover the original proof    +    {b:,} use a rule-generated bridge",
        ),
        29,
        "#ABEFDD",
        True,
        limit=1365,
    )
    p.im.resize((W, H), Image.Resampling.LANCZOS).quantize(
        colors=192, dither=Image.Dither.NONE
    ).save(p.DEST / ("pipeline-zh.png" if zh else "pipeline.png"), optimize=True)


if __name__ == "__main__":
    if (
        T["in_release"] != p.T["rows"]
        or DATA["teacher_enabled"]
        or T["in_release"] != A["identical_to_source"] + A["rewritten_bridge"]
        or T["deduplicated"] - DATA["held_rows"] != T["in_release"]
    ):
        raise ValueError("This illustration is scoped to the v0.1.0 production run")
    for language in (True, False):
        diagram(language)
