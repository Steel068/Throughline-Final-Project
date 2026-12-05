"""Where the API key comes from, and where it must never be.

No test here contacts a model. They check the two sources, the precedence
between them, and that a placeholder is treated as no key at all - which
matters, because a reviewer who copies .env.example without editing it should
get a clear message rather than a confusing HTTP 400.
"""

import os

from throughline.keyfile import (
    ENV_VAR, KEY_FILE, TEMPLATE, load_api_key, parse_env_file, where_to_put_it,
)


def test_an_explicit_key_wins():
    assert load_api_key("explicit") == "explicit"


def test_the_environment_variable_is_read(tmp_path=None):
    os.environ[ENV_VAR] = "from-environment"
    try:
        assert load_api_key() == "from-environment"
    finally:
        os.environ.pop(ENV_VAR, None)


def test_an_unedited_placeholder_counts_as_no_key():
    """Copying the template without editing it must not look like a key."""
    os.environ[ENV_VAR] = "paste-your-key-here"
    try:
        assert load_api_key() is None
    finally:
        os.environ.pop(ENV_VAR, None)


def test_the_env_file_parser_handles_what_a_key_file_contains(tmp_path):
    p = tmp_path / ".env"
    p.write_text(
        "# a comment\n"
        "\n"
        "export GEMINI_API_KEY = \"quoted-value\"\n"
        "OTHER=plain\n", encoding="utf-8")
    parsed = parse_env_file(p)
    assert parsed["GEMINI_API_KEY"] == "quoted-value"
    assert parsed["OTHER"] == "plain"


def test_a_missing_file_is_not_an_error():
    from pathlib import Path
    assert parse_env_file(Path("does-not-exist.env")) == {}


def test_the_message_names_the_file_and_the_variable():
    """A reviewer with no key should be told exactly what to do."""
    msg = where_to_put_it()
    assert KEY_FILE in msg and TEMPLATE in msg
    assert ENV_VAR in msg
    assert "aistudio.google.com" in msg
    assert "runs fully without one" in msg


def test_the_key_file_is_ignored_and_the_template_carries_no_key():
    """The file a reviewer edits (.env) is gitignored; the template they copy
    from is committed and holds no key. Collapsing the two publishes keys."""
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    ignored = (root / ".gitignore").read_text(encoding="utf-8")
    assert KEY_FILE in ignored
    template = (root / TEMPLATE).read_text(encoding="utf-8")
    assert "paste-your-key-here" in template
    assert "Do NOT put your key in this file" in template
