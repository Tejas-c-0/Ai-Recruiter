from api import db


def test_encrypt():
    db.Base.metadata.create_all(db.engine)
    with db.Session(db.engine) as s:
        a = db.Application(token=db.digest("abc"), role="ai")
        s.add(a)
        db.record(s, a, {"name": "private"}, "consent", True)
        s.commit()
        assert b"private" not in a.payload and db.unpack(a.payload)["name"] == "private"
        db.remove(s, a)
        s.commit()
        assert not s.query(db.Event).count()
