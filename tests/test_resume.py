import io

import pytest
from docx import Document

from api.resume import extract, matches, parse, roles


def resume(name="Example"):
    d = Document()
    d.add_paragraph(name)
    d.add_paragraph(
        "Built SQL dashboards with Excel Power BI Python pandas Tableau statistics"
    )
    d.add_paragraph("2 years experience as SQL analyst")
    d.add_paragraph("BTech")
    f = io.BytesIO()
    d.save(f)
    return f.getvalue()


def test_reverse():
    p = parse(extract(resume()))
    m = matches(p)
    assert m[0]["role"] == "data" and m[0]["score"] == 100
    assert matches(parse(extract(resume("Java Git")))) == m
    assert p["years"] == 2


@pytest.mark.parametrize("key", roles)
def test_each_specialist_ranks_first(key):
    evidence = " ".join(roles[key]["skills"])
    profile = parse(
        f"Applicant\nBuilt a project using {evidence}\nDeveloper experience in {evidence}\nBTech"
    )
    result = matches(profile)[0]
    assert result["role"] == key and result["score"] == 100
