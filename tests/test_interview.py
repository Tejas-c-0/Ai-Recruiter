from api.interview import clean, step


def test_followup():
    p = dict(name="Example", phone=[], links=[], email=[])
    d = dict(
        profile=p,
        match=dict(strengths=["sql"], gaps=[]),
        answers={},
        test=dict(parts={}),
    )
    assert "Example" not in clean("Example", p)
    assert not step("data", d)
    assert not step("data", d, "unsure") and d["follow"]
    for i in range(9):
        done = step("data", d, "unsure")
    assert done and len(d["transcript"]) == 10 and d["interview"] == 3
