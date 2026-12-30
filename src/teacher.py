"""Optional file boundary, never launches an agent. Untrusted responses are quarantined."""

from contract import require, sha, canonical


def request(meta, context, missing):
    item = dict(
        schema="lean.teacher.request.v1",
        parent=meta["id"],
        module=meta["module"],
        revision=meta["rev"],
        target=meta["target"],
        context=context,
        missing=sorted(missing),
        source=meta["sha"],
    )
    require(len(context.encode()) == meta["assign_byte"], "bad prefix")
    return dict(item, request_id=sha(canonical(item)))


def quarantine(job, reply):
    require(
        set(reply) == {"schema", "request_id", "proof", "model", "mode"}
        and reply["schema"] == "lean.teacher.response.v1",
        "response format",
    )
    require(
        job["request_id"] == reply["request_id"]
        and job["request_id"]
        == sha(canonical({k: v for k, v in job.items() if k != "request_id"})),
        "job",
    )
    require(
        reply["mode"] in ("independent", "hinted", "repair")
        and all(type(v) is str and v.strip() for v in reply.values()),
        "mode or fields",
    )
    return dict(reply, status="NEEDS_REPLAY", parent=job["parent"], publish=False)


def sample(d, parent=None):
    from pathlib import Path
    import json

    d = Path(d)
    with (d / "teacher-queue.jsonl").open("rb") as f:
        job = next(
            (r for r in map(json.loads, f) if not parent or r["parent"] == parent), None
        )
    require(job, "parent not in queue")
    with (d / "parents.jsonl").open("rb") as f:
        p = next(r for r in map(json.loads, f) if r["id"] == job["parent"])
    src = (d / "sources" / p["path"]).read_bytes()
    require(
        p["outcome"] == "new"
        and p["sha"] == sha(src) == job["source"]
        and job["until"] == p["assign_byte"],
        "parent changed",
    )
    return request(p, src[: job["until"]].decode(), job["missing"])


if __name__ == "__main__":
    import argparse, json
    from pathlib import Path

    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("data", type=Path, help="validated data directory")
    args.add_argument("--parent")
    args.add_argument("--reply", type=Path, help="response to validate and quarantine")
    a = args.parse_args()
    job = sample(a.data, a.parent)
    print(
        canonical(quarantine(job, json.loads(a.reply.read_bytes())) if a.reply else job)
    )
