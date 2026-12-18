"""Five interview topics with one evidence-seeking follow-up per topic."""

import re

from pydantic import BaseModel, Field

from . import ai
from .resume import roles


class Question(BaseModel):
    text: str = Field(min_length=10, max_length=500)


class Evaluation(BaseModel):
    communication: int = Field(ge=0, le=100)
    clarity: int = Field(ge=0, le=100)
    depth: int = Field(ge=0, le=100)
    consistency: int = Field(ge=0, le=100)
    problem_solving: int = Field(ge=0, le=100)
    collaboration: int = Field(ge=0, le=100)
    reason: str = Field(min_length=3, max_length=500)


def clean(text, profile):
    for value in [
        profile["name"],
        *profile["phone"],
        *profile["email"],
        *profile["links"],
    ]:
        if value:
            text = re.sub(re.escape(value), "[removed]", text, flags=re.I)
    return re.sub(
        r"(?im)^.*\b(age|religion|caste|gender|university|college|institute|born|male|female|hindu|muslim|christian|dob)\b.*$|\S+@\S+|\d{8,}",
        "[removed]",
        text,
    )


def step(role, d, answer=None):
    log = d.setdefault("transcript", [])
    p = d["profile"]
    ctx = dict(
        role=roles[role]["title"],
        skills=d["match"]["strengths"],
        test=clean(d["answers"].get("written", ""), p)[:1500],
        technical=d["test"]["parts"],
    )
    skill = ", ".join(ctx["skills"][:2]) or "your core skills"
    topics = [
        f"What motivates you to work as a {ctx['role']}?",
        f"Describe a project using {skill}. What did you personally deliver?",
        f"Your technical response included “{ctx['test'][:90]}”. How would you explain your approach to a client?",
        "Describe a disagreement with a teammate and how you resolved it.",
        roles[role].get(
            "scenario",
            "A release fails just before a deadline. How do you respond and communicate risk?",
        ),
    ]
    follow = False
    if answer is not None:
        a = clean(answer, p)
        if ai.provider == "offline":
            score = min(100, len(a.split()) * 3)
            ev = Evaluation(
                **{k: score for k in Evaluation.model_fields if k != "reason"},
                reason="Practice only. Word count proxy across all dimensions.",
            )
        else:
            ev = ai.ask(
                Evaluation,
                role,
                "Assess each dimension 0-100 against concrete evidence. Explain limitations.",
                dict(ctx, question=d["question"], answer=a),
            )
        values = ev.model_dump()
        score = round(sum(v for k, v in values.items() if k != "reason") / 6)
        follow = not d.get("follow") and (score < 65 or ev.depth < 50)
        log.append(
            dict(
                question=d["question"],
                answer=a,
                score=score,
                rubric=values,
                follow=d.get("follow", False),
            )
        )
    index = sum(not t["follow"] for t in log)
    if index >= len(topics) and not follow:
        d.pop("question", None)
        d["interview"] = round(sum(t["score"] for t in log) / len(log))
        if ai.provider != "offline":
            d["summary"] = ai.ask(
                Question,
                role,
                "Summarize job evidence and gaps in two sentences.",
                dict(ctx, interview=log),
            ).text
        else:
            d["summary"] = (
                "Practice only. Demonstrated skills include "
                + skill
                + ". Verify "
                + ", ".join(d["match"]["gaps"][:3])
            )
        return True
    topic = (
        (
            "Give a specific action and measurable outcome for your last answer about "
            + log[-1]["question"][:120]
        )
        if follow
        else topics[index]
    )
    d["follow"] = follow
    d["question"] = (
        topic
        if ai.provider == "offline"
        else ai.ask(
            Question,
            role,
            "Ask one concise interview question on this topic. Use the supplied evidence.",
            dict(ctx, topic=topic, previous=log[-1:]),
        ).text
    )
    return False
