from contextlib import closing

import pytest

import db
import seed


@pytest.mark.parametrize("existing", ["missing", "empty", "schema"])
def test_seed_once(tmp_path, existing):
    path = tmp_path / "demo.sqlite3"
    if existing == "empty":
        path.touch()
    with closing(db.connect(path)) as conn:
        if existing == "schema":
            db.setup(conn)
        assert seed.seed(conn)
        assert len(db.queue(conn)) == 9
        with conn:
            conn.execute("UPDATE customers SET name='Edited' WHERE id=1")
        before = list(conn.iterdump())
    with closing(db.connect(path)) as conn:
        assert not seed.seed(conn)
        assert list(conn.iterdump()) == before


def test_failed_seed_can_retry(monkeypatch):
    with closing(db.connect(":memory:")) as conn:
        def fail_review(*args, **kwargs):
            raise RuntimeError("interrupted")

        with monkeypatch.context() as patch:
            patch.setattr(db, "review", fail_review)
            with pytest.raises(RuntimeError, match="interrupted"):
                seed.seed(conn)
        assert seed.seed(conn)
        assert len(db.queue(conn)) == 9
