import re
from functools import lru_cache


def mask(text):
    # Preserve line numbers and offsets. Lean identifiers can contain apostrophes.
    parts = re.compile(r'/-|-/|--[^\n]*|"(?:[^"\\]|\\.)*"')
    left = 0
    start = 0
    out = []
    depth = 0
    pos = 0
    while True:
        m = tokens.search(text, pos) if depth else parts.search(text, pos)
        if not m:
            break
        t = m[0]
        pos = m.end()
        if depth:
            depth += 1 if t == "/-" else -1
            if not depth:
                out.append(re.sub(r"[^\n]", " ", text[left:pos]))
                start = pos
        elif t != "-/":
            left = m.start()
            out.append(text[start:left])
            if t == "/-":
                depth = 1
            else:
                out.append(re.sub(r"[^\n]", " ", t))
                start = pos
    if depth:
        raise ValueError("unclosed comment")
    return "".join(out) + text[start:]


tokens = re.compile(r"/-|-/")
decl = re.compile(
    r"(?m)^(?:@\[[^\n]*?\][ \t]+)?(?:(?:private|protected|public|noncomputable|local)\s+)*(?:theorem|lemma)\s+([\w.'₀-₉]+)"
)


def norm(s):
    return " ".join(re.findall(r"[\w']+|[^\s]", mask(s)))


def grams(s):
    t = ["VAR" if re.fullmatch("[a-zA-Zα-ωΑ-Ω][₀-₉]*", w) else w for w in s.split()]
    return set(zip(*(t[i:] for i in range(5))))


@lru_cache(maxsize=384)
def normalized(s):
    try:
        return norm(s)
    except ValueError:
        return " ".join(re.findall(r"[\w']+|[^\s]", s))


def cleanstmt(t):
    s = mask(t)
    m = decl.search(s)
    if not m:
        m = re.search(r"\b(?:theorem|lemma)\s+[\w.'₀-₉]+", s)
    return normalized(s[m.end() if m else 0 : s.rfind(":=")])
