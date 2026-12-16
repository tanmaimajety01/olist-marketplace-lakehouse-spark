import os
import sys
import tempfile
from pathlib import Path

import pytest

# Point the lake at a throwaway folder *before* the package reads its config.
_TMP = tempfile.mkdtemp(prefix="olist_test_lake_")
os.environ["OLIST_LAKE_DIR"] = _TMP
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@pytest.fixture(scope="session")
def spark():
    from olist_lakehouse.spark import get_spark

    s = get_spark("olist-tests", hive=False)
    yield s
    s.stop()
