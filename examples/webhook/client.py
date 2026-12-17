"""Pass only the disposable endpoint and database to the reusable adapter."""
import os
from pathlib import Path
import sys

os.environ["ASIM_TEST_PORT"] = sys.argv[1]
os.environ["ASIM_TEST_DB"] = sys.argv[2]
from adapter import main

sys.argv = ["adapter.py", str(Path(__file__).with_name("settings.json"))]
main()
