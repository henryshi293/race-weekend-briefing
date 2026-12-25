import sqlite3

import pytest

from briefing.data import DB_PATH, download


@pytest.fixture(scope="session")
def db():
    connection = sqlite3.connect(download())
    yield connection
    connection.close()


@pytest.fixture(scope="session", autouse=True)
def race_data():
    assert download() == DB_PATH
