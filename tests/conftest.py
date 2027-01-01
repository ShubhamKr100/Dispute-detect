import pytest
import db
import seed


@pytest.fixture
def conn():
    connection = db.connect(":memory:")
    seed.seed(connection)
    yield connection
    connection.close()
