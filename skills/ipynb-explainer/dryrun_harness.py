"""Dry-run an explorer notebook against stub responses, offline. Copy to the scratchpad and fill in STUBS/ENV_TEXT/checks.

    uv run python -I dryrun_harness.py <notebook.ipynb>

- Runs in a temp dir holding a FAKE .env (same block layout; the active block is the wrong environment on purpose),
  so real credentials are never loaded.
- requests.get/post are answered from STUBS by URL substring; any unmatched or Session-level call raises.
- display() output goes to stdout. Nothing is written into the notebook.
"""

import json
import os
import sys
import tempfile

import IPython.display
import requests

# '#! <name>' blocks as in the real .env; values are fake.
ENV_TEXT = """
#! Service (Prod)
# SVC_URL = "https://prod.example.test"
# SVC_USER = "u"
# SVC_SECRET = "s"

#! Service (Staging)
SVC_URL = "https://staging.example.test"
SVC_USER = "u"
SVC_SECRET = "s"
"""

# URL substring -> response body (a list = successive pages for the same URL). Cover every record type and code:
# null fields, missing keys, numbers as strings, codes the verdict does not use.
STUBS: dict[str, object] = {
    "prod.example.test/<path>": {"<results_key>": [], "<next_link_key>": None},
}


class _Resp:
    def __init__(self, body, url):
        self.status_code, self._body, self.url, self.text = 200, body, url, json.dumps(body)[:300]

    def json(self):
        return self._body

    def raise_for_status(self):
        pass


_pages: dict[str, int] = {}


def _answer(method, url, *args, **kwargs):
    for key, body in STUBS.items():
        if key in url:
            if isinstance(body, list):
                i = _pages.get(key, 0)
                _pages[key] = i + 1
                body = body[min(i, len(body) - 1)]
            return _Resp(body, url)
    raise RuntimeError(f"unstubbed {method} {url}")


def _no_session(*args, **kwargs):
    raise RuntimeError("Session-level request blocked in dry run")


requests.get = lambda url, *a, **k: _answer("GET", url, *a, **k)
requests.post = lambda url, *a, **k: _answer("POST", url, *a, **k)
requests.Session.request = _no_session


def _display(obj):
    if hasattr(obj, "data"):
        print(obj.data)
    elif hasattr(obj, "to_string"):
        print(obj.to_string(max_rows=60))
    else:
        print(obj)


IPython.display.display = _display

nb = json.load(open(sys.argv[1]))
workdir = tempfile.mkdtemp()
with open(os.path.join(workdir, ".env"), "w") as fh:
    fh.write(ENV_TEXT)
os.chdir(workdir)

g: dict = {}
for i, cell in enumerate(c for c in nb["cells"] if c["cell_type"] == "code"):
    print(f"\n===== code cell {i} =====")
    exec("".join(cell["source"]), g)
    g["display"] = _display  # the notebook's own `from IPython.display import display` rebinds it

# Final asserts: the figures the notebook must reproduce from the stubs.
verdict = g["verdict"]
assert (verdict["result"] == "MATCH").sum() == verdict["expected"].notna().sum(), verdict
print("\nDRY RUN OK")
