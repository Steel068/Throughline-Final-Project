"""Command line entry point.

    python -m throughline run      corpus/P2-demo        analyse a package
    python -m throughline run --adapter gemini           use a real model
    python -m throughline serve    corpus/P2-demo        open the workbench
    python -m throughline evidence                       write docs/evidence
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .model import Actor, Role
from .pipeline import run

PARALEGAL = Actor("u-okafor", "D. Okafor", Role.PARALEGAL)
ATTORNEY = Actor("u-feld", "M. Feld", Role.ATTORNEY)


def _adapter(name: str):
    """rule-based by default; gemini only when explicitly asked for."""
    if name == "gemini":
        from .adapters import GeminiAdapter
        return GeminiAdapter()
    from .adapters import RuleBasedAdapter
    return RuleBasedAdapter()


def _run(package_dir: str, package_id: str, adapter_name: str = "rule-based"):
    return run(package_dir=package_dir, package_id=package_id,
               matter_ref="M-2026-0144", actors=(PARALEGAL, ATTORNEY),
               adapter=_adapter(adapter_name))


def cmd_run(args) -> int:
    from collections import Counter
    from .pipeline import SYSTEM
    ctx = _run(args.package, args.id, args.adapter)
    st = ctx.register.statements_for(SYSTEM, ctx.package_id)
    fd = ctx.register.findings_for(SYSTEM, ctx.package_id)
    print(f"package {ctx.package_id}   adapter {ctx.adapter_name}")
    print(f"  {len(st)} statements, {len(fd)} findings, "
          f"{len(ctx.audit.events)} recorded events")
    print("  status :", dict(Counter(s.examination_status.value for s in st)))
    print("  finding:", dict(Counter(f.finding_type.value for f in fd)))
    print()
    for f in fd:
        print(f"  {f.finding_id}  {f.finding_type.value}")
        print(f"      {f.detail}")
    print()
    print("No statement is reported without a status, and nothing above says "
          "this package is clean.")
    return 0


def cmd_serve(args) -> int:
    from .workbench import make_server
    ctx = _run(args.package, args.id, args.adapter)
    srv = make_server(ctx, PARALEGAL, ATTORNEY, port=args.port)
    print(f"Review workbench for {ctx.package_id}")
    print(f"  paralegal view  http://127.0.0.1:{args.port}/paralegal_view")
    print(f"  attorney view   http://127.0.0.1:{args.port}/attorney_view")
    print(f"  report          http://127.0.0.1:{args.port}/report")
    print("Ctrl-C to stop.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    return 0


def cmd_evidence(args) -> int:
    from .evidence import write_all
    paths = write_all(Path(args.out))
    for p in paths:
        print("wrote", p)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="throughline")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="analyse a package and print findings")
    r.add_argument("package", nargs="?", default="corpus/P2-demo")
    r.add_argument("--id", default="P2")
    r.add_argument("--adapter", default="rule-based",
                   choices=["rule-based", "gemini"],
                   help="gemini requires GEMINI_API_KEY in the environment")
    r.set_defaults(fn=cmd_run)
    s = sub.add_parser("serve", help="open the two-view review workbench")
    s.add_argument("package", nargs="?", default="corpus/P2-demo")
    s.add_argument("--id", default="P2")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--adapter", default="rule-based",
                   choices=["rule-based", "gemini"])
    s.set_defaults(fn=cmd_serve)
    e = sub.add_parser("evidence", help="regenerate docs/evidence")
    e.add_argument("--out", default="docs/evidence")
    e.set_defaults(fn=cmd_evidence)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
