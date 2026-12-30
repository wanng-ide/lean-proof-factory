"""Draw the two v0.1.0 process diagrams from the aggregate production record."""

import json
from PIL import Image, ImageDraw
import plot_release as p
from plot_release import text, box, line, n, lang, TEAL, NAVY, WHITE, BLUE, SUB, AMBER

DATA = json.loads((p.DEST / "production.json").read_text())
T = DATA["totals"]
A = DATA["answer_origin"]
W, H = 1560, 1410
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
    box(0, 0, 16, H, TEAL)
    f = lang
    text(64, 49, "LEAN PROOF CORPUS     /     v0.1.0", 24, TEAL, True)
    text(
        1496,
        49,
        "PIN Team     /     Junjie Wang   ·   Yuhan Sun",
        22,
        SUB,
        True,
        "right",
    )
    box(64, 82, 1432, 2, "#DDE8EB")
    text(
        64,
        142,
        f("从 Lean 源码到训练示范", "From Lean source to training examples"),
        49,
        NAVY,
        True,
        limit=1050,
    )
    text(1496, 143, "PYTHON   +   LEAN 4", 26, TEAL, True, "right")
    col(
        64,
        205,
        f("01   锁定 Physlib", "01   Pin Physlib"),
        f(f"{DATA['modules']:,} 个模块", f"{DATA['modules']:,} modules"),
        f("固定工具链，按依赖顺序编译", "Pin dependencies and build imports"),
        NAVY,
    )
    col(
        555,
        205,
        f("02   Lean 解析与执行", "02   Lean parses and elaborates"),
        f(f"{DATA['scanned']:,} 个声明", f"{DATA['scanned']:,} declarations"),
        f("提取边界、目标、引理与证明项", "Extract goals, lemmas and proof terms"),
        BLUE,
    )
    col(
        1046,
        205,
        f("03   筛选父定理", "03   Screen parent theorems"),
        f(
            f"{DATA['candidate_parents']:,} 个候选父题",
            f"{DATA['candidate_parents']:,} parents",
        ),
        f("检查私有声明、留出集与依赖", "Filter private names and held-out facts"),
    )
    for x in (520, 1011):
        arrow(x, 287, x + 29, 287)
    arrow(1271, 373, 1271, 409)
    tile(64, 412, 1432, 80, NAVY)
    text(
        92,
        452,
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
        452,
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
        arrow(mid, 493, mid, 523)
        tile(x, 527, 272, 150, GRAY)
        text(
            mid,
            561,
            f(title + " · " + key, key.capitalize()),
            24,
            NAVY,
            True,
            "center",
            245,
        )
        text(mid, 606, f(desc, label), 22, SUB, False, "center", 245)
        text(mid, 649, f"{DATA['tasks'][key]['attempted']:,}", 28, TEAL, True, "center")
        arrow(mid, 680, mid, 709)
    tile(64, 713, 1432, 127, SKY)
    text(
        92,
        754,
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
        754,
        f(f"{T['passed']:,} 条通过", f"{T['passed']:,} passed"),
        33,
        BLUE,
        True,
        "right",
    )
    text(
        92,
        806,
        f(
            "检查类型、公理与未完成目标。续写核对状态，修复复现诊断，桥接检查中间命题确实被使用。",
            "Check types, axioms and open goals. Match the saved goal, reproduce the diagnostic or verify use of the bridge.",
        ),
        24,
        NAVY,
        False,
        limit=1372,
    )
    arrow(289, 842, 289, 879)
    col(
        64,
        883,
        f("06   同题同类最多选一条", "06   Select one per parent and task"),
        f"{T['selected']:,}",
        f("保留通过检查的候选", "Keep qualifying examples"),
    )
    col(
        555,
        883,
        f("07   跨模块去重", "07   Deduplicate across modules"),
        f"{T['deduplicated']:,}",
        f("对照声明名、题面和目标类型", "Compare names, statements and types"),
    )
    col(
        1046,
        883,
        f("08   核对来源与分发范围", "08   Review source scope"),
        f"{T['in_release']:,}",
        f(
            f"暂缓 {DATA['held_rows']:,} 条，按来源拆分",
            f"Hold {DATA['held_rows']:,} rows and split by source",
        ),
    )
    for x in (520, 1011):
        arrow(x, 966, x + 29, 966)
    arrow(1271, 1050, 1271, 1082)
    tile(64, 1086, 1432, 162, "#113C48")
    text(
        94,
        1132,
        f(
            f"首版   {T['in_release']:,} 条训练示范",
            f"Release    {T['in_release']:,} training examples",
        ),
        36,
        WHITE,
        True,
        limit=804,
    )
    text(
        1466,
        1132,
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
        1195,
        f(
            f"{a:,} 条拼回上游原证明     +     {b:,} 条规则改写的桥接证明",
            f"{a:,} recover the original proof    +    {b:,} use a rule-generated bridge",
        ),
        29,
        "#ABEFDD",
        True,
        limit=1365,
    )
    tile(64, 1282, 1432, 86, "#FFF2E6")
    text(92, 1325, f("独立研究分支", "Separate research"), 26, AMBER, True, limit=244)
    text(
        376,
        1325,
        f(
            "教师模型曾用于多解与首错修复实验",
            "Teacher models tried new proofs and repairs",
        ),
        25,
        "#75431F",
        False,
        limit=740,
    )
    text(
        1466,
        1325,
        f("首版收录教师答案  0 条", "0 teacher answers included"),
        26,
        AMBER,
        True,
        "right",
        365,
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
