import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# Tests must never touch the real database.
os.environ["MONGODB_DB"] = "nexus_os_test"

import rate_limit  # noqa: E402
from db import get_db  # noqa: E402

# test_echo_backend.py is a standalone script (it runs its checks on import and
# exits), so pytest must not collect it.
collect_ignore = ["test_echo_backend.py"]


@pytest.fixture(autouse=True)
def clean_test_database():
    """Start every test with an empty test database."""
    database = get_db()
    assert database.name.endswith("_test"), "Refusing to clear a non-test database"
    for name in database.list_collection_names():
        database[name].delete_many({})


@pytest.fixture(autouse=True)
def reset_rate_limits():
    rate_limit.reset()