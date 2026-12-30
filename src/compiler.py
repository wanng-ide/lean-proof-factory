from engine import *


def compiler():
    import isolated

    isolated.W = Path(os.path.relpath(W / "bin"))
    isolated.W.mkdir(exist_ok=True)
    exe = isolated.W / "phys"
    manifest = isolated.W / "compiled.json"
    k = sha(
        canonical(
            [
                digest(lean),
                *[
                    digest(S / f)
                    for f in [
                        "Check.lean",
                        "guard.lean",
                        "harvest.lean",
                        "cpu.c",
                        "isolated.py",
                    ]
                ],
            ]
        )
    )
    if not valid(maybe(manifest), k, isolated.W):
        isolated.compile_checker("phys", environment(), harvest=True)
        save(manifest, dict(status="ok", key=k, outputs={"phys": digest(exe)}))
    return manifest


if __name__ == "__main__":
    os.chdir(S)
    print(compiler())
    for n, h in read(S / "inputs/lock.json").items():
        require(digest(S / "inputs" / n) == h, n)
    save(W / "templates.json", read(S / "inputs/instructions.json"))
    print("instructions", digest(W / "templates.json"))
