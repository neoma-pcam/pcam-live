"""Load KEY=VALUE lines from a local secrets file into os.environ. Values are never printed or returned."""
import os

ALLOWED = ("EXG_",)


def load(path):
    """Returns the list of variable NAMES that were set (non-empty values only)."""
    names = []
    with open(path, encoding="utf-8-sig") as f:          # tolerate a BOM written by Notepad
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'").strip()
            if k.startswith(ALLOWED) and v:
                os.environ[k] = v; names.append(k)
    return names
