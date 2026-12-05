"""Where the Gemini API key comes from.

Two sources, checked in order:

1. the environment variable ``GEMINI_API_KEY``
2. a ``.env`` file in the repository root

``.env`` is listed in ``.gitignore`` and is never committed. The template it is
copied from, ``Google API Key Insert``, is committed and holds no key. The brief requires that no credentials be published, and this
arrangement satisfies it while still giving a reviewer one obvious file to
edit.

No dependency is used. The parser handles ``KEY=value``, optional ``export``,
quoted values and ``#`` comments, which is all a key file needs.
"""

import os
from pathlib import Path
from typing import Dict, Optional

ENV_VAR = "GEMINI_API_KEY"
KEY_FILE = ".env"
TEMPLATE = "Google API Key Insert"
PLACEHOLDERS = {"", "paste-your-key-here", "your-key-here", "changeme"}


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def parse_env_file(path: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not path.is_file():
        return out
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.lower().startswith("export "):
            line = line[7:]
        name, _, value = line.partition("=")
        value = value.strip().strip('"').strip("'")
        out[name.strip()] = value
    return out


def load_api_key(explicit: Optional[str] = None) -> Optional[str]:
    """Return the key, or None. Never raises, never logs the value."""
    if explicit:
        return explicit
    from_env = os.environ.get(ENV_VAR, "").strip()
    if from_env and from_env not in PLACEHOLDERS:
        return from_env
    value = parse_env_file(_repo_root() / KEY_FILE).get(ENV_VAR, "").strip()
    if value and value not in PLACEHOLDERS:
        return value
    return None


def where_to_put_it() -> str:
    """The message shown when no key is found. Names the file explicitly."""
    return (
        f"No Gemini API key found.\n\n"
        f"The prototype runs fully without one on the default rule-based "
        f"adapter; a key is needed only for --adapter gemini.\n\n"
        f"To add one:\n"
        f"  1. Get a key at https://aistudio.google.com/apikey\n"
        f"  2. Copy '{TEMPLATE}' and name the copy exactly '{KEY_FILE}'\n"
        f"  3. Put the key in it:  {ENV_VAR}=your-key-here\n\n"
        f"Looked for, in order:\n"
        f"  the {ENV_VAR} environment variable\n"
        f"  {_repo_root() / KEY_FILE}\n\n"
        f"'{KEY_FILE}' is listed in .gitignore and is never committed. Do not "
        f"put your key in '{TEMPLATE}' - that file is committed.")
