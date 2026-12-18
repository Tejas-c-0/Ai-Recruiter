import os

limits = {
    k: int(os.getenv(k.upper() + "_PASS", v))
    for k, v in dict(resume=65, test=70, interview=75).items()
}
if not all(0 <= v <= 100 for v in limits.values()):
    raise ValueError("Invalid thresholds")
next_stage = {"resume": "test", "test": "interview", "interview": "recommended"}


def advance(a, d, stage, score):
    a.score = score
    d["round"] = stage
    d["threshold"] = limits[stage]
    a.stage = next_stage[stage] if score >= limits[stage] else "rejected"
    d["reason"] = f"{stage.title()} score {score}/100. Required {limits[stage]}."
    if stage == "resume" and d["match"]["gaps"]:
        d["reason"] += " Missing evidence for " + ", ".join(d["match"]["gaps"])
