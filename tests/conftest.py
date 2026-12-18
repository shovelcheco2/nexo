import os
import sys

os.environ["GSETTINGS_BACKEND"] = "memory"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
