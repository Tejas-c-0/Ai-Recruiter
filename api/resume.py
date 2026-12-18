"""Extract identity separately and score only allowlisted evidence."""

import io
import json
import os
import re
import zipfile
from functools import cache
from pathlib import Path

from docx import Document
from pypdf import PdfReader

roles = json.loads(Path("roles.json").read_text())
terms = set(k for r in roles.values() for k in r["skills"])


def extract(raw: bytes) -> str:
    f = io.BytesIO(raw)
    if raw.startswith(b"%PDF"):
        pdf = PdfReader(f)
        if len(pdf.pages) > 25:
            raise ValueError("Page limit")
        text = "\n".join(p.extract_text() for p in pdf.pages)
    else:
        with zipfile.ZipFile(f) as z:
            if sum(i.file_size for i in z.infolist()) > 20000000:
                raise ValueError("Expanded size limit")
        doc = Document(f)
        text = "\n".join(
            [p.text for p in doc.paragraphs]
            + [c.text for t in doc.tables for row in t.rows for c in row.cells]
        )
    if not 30 <= len(text.strip()) <= 150000:
        raise ValueError("Unreadable document")
    return text.strip()


def skills(text):
    return sorted(
        k for k in terms if re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", text, re.I)
    )


def parse(text: str) -> dict:
    name, _, body = text.partition("\n")
    lines = [line.strip() for line in body.splitlines() if line.strip()]

    def select(pattern):
        return [line for line in lines if re.search(pattern, line, re.I)][:10]

    years = re.findall(r"\b(\d{1,2})\+?\s*(?:years?|yrs?)\b(?!\s*old)", body, re.I)
    return dict(
        name=name[:100],
        email=re.findall(r"[\w.+-]+@[\w.-]+\.\w+", text),
        phone=re.findall(r"(?:\+91[ -]?)?[6-9]\d{9}", text),
        links=re.findall(r"https?://\S+", text),
        education=select(
            r"\b(b\.?tech|m\.?tech|bsc|msc|bca|mca|degree|bachelor|master|phd)\b"
        ),
        projects=select(r"built|developed|implemented|deployed|project\b"),
        experience=select(r"engineer|analyst|developer|intern|experience|years"),
        years=max(map(int, years), default=0),
        skills=skills(
            re.sub(
                r"https?://\S+|\S+@\S+|(?im:^[^\n]*(?:college|university|institute|gender|religion|caste|dob)[^\n]*)",
                "",
                body,
            )
        ),
    )


@cache
def encoder(model):
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=model)


def matches(p: dict) -> list:
    result = []
    for key, r in roles.items():
        hit = sorted(set(p["skills"]) & set(r["skills"]))
        gap = sorted(set(r["skills"]) - set(hit))
        ratio = len(hit) / len(r["skills"])
        related = any(set(skills(line)) & set(hit) for line in p["projects"])
        experience = any(set(skills(line)) & set(hit) for line in p["experience"])
        parts = dict(
            skills=round(55 * ratio),
            projects=15 * int(related),
            education=5 * bool(p["education"]),
            experience=15 * int(experience),
            keywords=round(10 * ratio),
        )
        if model := os.getenv("EMBED_MODEL"):
            x, y = encoder(model).embed(
                [
                    "Experienced in " + ", ".join(p["skills"]),
                    r["title"] + " requires " + ", ".join(r["skills"]),
                ]
            )
            parts["skills"] = round(40 * ratio)
            parts["semantic"] = (
                round(15 * max(0, min(1, float(x @ y)))) if p["skills"] else 0
            )
        result.append(
            dict(
                role=key,
                score=sum(parts.values()),
                strengths=hit,
                gaps=gap,
                parts=parts,
            )
        )
    return sorted(result, key=lambda m: -m["score"])
