"""Exercise Streamlit screens against a temporary database."""
from datetime import date, timedelta
from pathlib import Path

from streamlit.testing.v1 import AppTest

import config as c


def test_screens(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "DB_PATH", tmp_path / "test.sqlite3")
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=15).run()
    app.selectbox[0].select(7).run()
    app.text_area[0].input("I was charged twice").run()
    assert app.selectbox[1].value == c.DUPLICATE
    app.selectbox[2].select(12).run()
    assert app.button[0].disabled
    app.number_input[0].set_value(100).run()
    assert app.warning and app.button[0].disabled
    app.number_input[0].set_value(2000)
    app.date_input[0].set_value(date.today() - timedelta(days=2))
    app.text_input[0].input("Blue Kite").run()
    assert not app.button[0].disabled
    app.checkbox[0].check().run()
    app.button[0].click().run()
    assert not app.exception
    assert app.radio[0].value == "Case Detail"
    assert "Closed" in app.subheader[0].value

    app.radio[0].set_value("Case Queue").run()
    app.selectbox[0].select("Pending").run()
    assert [b.label for b in app.button] == ["CD-008", "CD-009", "CD-002", "CD-003"]
    app.button[-1].click().run()
    app.text_input[0].input("Checked claim").run()
    app.button[0].click().run()
    assert "different analyst" in app.info[0].value
    app.selectbox[1].select(c.ANALYSTS[1]).run()
    app.text_input[0].input("Second check").run()
    app.button[0].click().run()
    assert "Closed" in app.subheader[0].value

    app.radio[0].set_value("Dashboard").run()
    assert [m.value for m in app.metric][:3] == ["10", "30.0%", "3"]
    app.text_input[0].input("Pause auto-resolution")
    app.button[0].click().run()
    assert not app.exception
    assert app.button[0].label == "Turn off"
