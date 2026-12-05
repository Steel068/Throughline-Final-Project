"""A8 - Review workbench. Two authorized views over one register.

The paralegal view presents every statement and finding with its evidence and
accepts confirm, correct, reject and escalate. The attorney view presents
unresolved findings with their evidence and every non-checkable or uncertain
statement, and accepts approve, return, or accept-with-open-items.

A8 is the only element that may write a disposition, and only with a named
actor. The authority boundary lives in the permissions on these two views and
in the actor recorded on every disposition - not in the component diagram,
because one application serves both roles. A reviewer checking the split looks
at the actor on each Disposition record.

Standard library only: http.server, no framework.
"""

from __future__ import annotations

import html
import json
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Optional

from .model import Actor, DispositionAction, ExaminationStatus, Role, View
from .register import DispositionWriter

CSS = """
*{box-sizing:border-box}body{font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;
margin:0;background:#f6f7f9;color:#1b1f24}
header{background:#1f3864;color:#fff;padding:14px 22px}
header b{font-size:18px}header span{opacity:.8;margin-left:10px;font-size:13px}
nav{background:#2b4a7d;padding:8px 22px}nav a{color:#cfe0ff;margin-right:18px;
text-decoration:none;font-size:14px}nav a.on{color:#fff;font-weight:600;
border-bottom:2px solid #fff;padding-bottom:4px}
main{max-width:1040px;margin:22px auto;padding:0 18px}
.card{background:#fff;border:1px solid #d8dee6;border-radius:6px;padding:14px 16px;
margin-bottom:12px}
.row{display:flex;gap:10px;align-items:flex-start}
.badge{display:inline-block;padding:2px 8px;border-radius:10px;font-size:12px;
font-weight:600;white-space:nowrap}
.supported{background:#e6f4ea;color:#1e6b4f}.unsupported{background:#fbeaea;color:#b3261e}
.mismatched{background:#fdf3e3;color:#b26b00}.uncertain{background:#eef0f3;color:#5a6472}
.not_examined{background:#f4f0fa;color:#6b3fa0}.superseded{background:#fdf3e3;color:#b26b00}
.ev{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12.5px;color:#444;
background:#f8f9fb;border-left:3px solid #c3cbd8;padding:7px 10px;margin-top:7px;
white-space:pre-wrap}
form{display:inline}button{font:13px inherit;padding:5px 11px;margin-right:5px;
border:1px solid #c3cbd8;background:#fff;border-radius:4px;cursor:pointer}
button:hover{background:#eef2f8}button.p{background:#1f3864;color:#fff;border-color:#1f3864}
.done{color:#1e6b4f;font-size:13px}.open{color:#b3261e;font-weight:600;font-size:13px}
h2{font-size:15px;margin:22px 0 10px;color:#1f3864;text-transform:uppercase;
letter-spacing:.04em}
.note{background:#fdf3e3;border:1px solid #e3c893;border-radius:6px;padding:12px 14px;
margin-bottom:16px;font-size:14px}
.stmt{font-size:14px}.meta{color:#6b7480;font-size:12.5px}
"""


def _page(title: str, view: View, actor: Actor, body: str) -> bytes:
    nav = "".join(
        f'<a class="{"on" if v is view else ""}" href="/{v.value}">'
        f'{v.value.replace("_"," ")}</a>'
        for v in (View.PARALEGAL, View.ATTORNEY))
    return (f"<!doctype html><meta charset=utf-8><title>{html.escape(title)}</title>"
            f"<style>{CSS}</style>"
            f"<header><b>Throughline</b><span>{html.escape(title)}</span>"
            f"<span>signed in as {html.escape(actor.name)} "
            f"({actor.role.value})</span></header>"
            f"<nav>{nav}</nav><main>{body}</main>").encode()


def _badge(status: ExaminationStatus) -> str:
    return (f'<span class="badge {status.value}">'
            f'{status.value.replace("_"," ")}</span>')


def make_server(ctx, paralegal: Actor, attorney: Actor,
                host: str = "127.0.0.1", port: int = 8000) -> HTTPServer:
    reg = ctx.register

    def actor_for(view: View) -> Actor:
        return attorney if view is View.ATTORNEY else paralegal

    def finding_card(f, actor: Actor, view: View) -> str:
        d = reg.disposition_of(f.finding_id)
        st = reg.statements.get(f.subject)
        ev = ""
        link = next((l for l in reg.links.values()
                     if l.link_id == f.evidence_ref), None)
        rec = next((r for r in reg.search_records.values()
                    if r.record_id == f.evidence_ref), None)
        if link:
            ev = (f'{link.exhibit_id} p{link.page}  (confidence '
                  f'{link.match_confidence})\n"{link.quoted_passage}"')
        elif rec:
            ev = (f"search record {rec.record_id}\n"
                  f"searched {len(rec.exhibits_searched)} exhibits: "
                  f"{', '.join(rec.exhibits_searched)}\n"
                  f"criteria: {rec.criteria_applied}")
        if d:
            state = (f'<span class="done">{d.action.value} by '
                     f'{html.escape(d.actor_name)} &middot; {d.view.value} '
                     f'&middot; {d.decided_at}</span>')
            buttons = ""
        else:
            state = '<span class="open">open &mdash; no disposition</span>'
            acts = ([("confirm", DispositionAction.CONFIRMED),
                     ("correct", DispositionAction.CORRECTED),
                     ("reject", DispositionAction.REJECTED),
                     ("escalate", DispositionAction.ESCALATED)]
                    if view is View.PARALEGAL else
                    [("accept with open items", DispositionAction.ACCEPTED_OPEN)])
            buttons = "".join(
                f'<form method=post action="/{view.value}/dispose">'
                f'<input type=hidden name=subject value="{f.finding_id}">'
                f'<input type=hidden name=action value="{a.value}">'
                f'<button{" class=p" if lbl=="confirm" else ""}>{lbl}</button>'
                f'</form>' for lbl, a in acts)
        return (f'<div class=card><div class=row><div style="flex:1">'
                f'<b>{f.finding_id}</b> &nbsp;'
                f'<span class="badge mismatched">'
                f'{f.finding_type.value.replace("_"," ")}</span>'
                f'<div class=stmt style="margin-top:6px">'
                f'{html.escape(f.detail)}</div>'
                + (f'<div class=meta style="margin-top:4px">statement: '
                   f'{html.escape(st.text)}</div>' if st else "")
                + (f'<div class=ev>{html.escape(ev)}</div>' if ev else "")
                + f'<div style="margin-top:9px">{state}</div>'
                  f'<div style="margin-top:8px">{buttons}</div>'
                  f'</div></div></div>')

    def paralegal_body() -> str:
        a = actor_for(View.PARALEGAL)
        findings = reg.findings_for(a, ctx.package_id)
        pend = [f for f in findings if reg.disposition_of(f.finding_id) is None]
        done = [f for f in findings if reg.disposition_of(f.finding_id)]
        out = [f'<div class=note><b>{len(pend)} findings open, '
               f'{len(done)} dispositioned.</b> The package cannot reach '
               f'attorney review while any finding is open. An escalation is '
               f'a disposition and may proceed.</div>', "<h2>Findings</h2>"]
        out += [finding_card(f, a, View.PARALEGAL) for f in pend + done]
        out.append("<h2>Every statement</h2>")
        for s in sorted(reg.statements_for(a, ctx.package_id),
                        key=lambda s: s.ordinal):
            link = next((l for l in reg.links.values()
                         if l.statement_id == s.statement_id), None)
            out.append(
                f'<div class=card><div class=row>{_badge(s.examination_status)}'
                f'<div style="flex:1"><div class=stmt>'
                f'<b>{s.statement_id}</b> {html.escape(s.text)}</div>'
                + (f'<div class=ev>{html.escape(link.exhibit_id)} p{link.page}'
                   f'\n"{html.escape(link.quoted_passage)}"</div>'
                   if link else "")
                + '</div></div></div>')
        return "".join(out)

    def attorney_body() -> str:
        a = actor_for(View.ATTORNEY)
        findings = reg.findings_for(a, ctx.package_id)
        pend = [f for f in findings if reg.disposition_of(f.finding_id) is None]
        esc = [f for f in findings
               if (d := reg.disposition_of(f.finding_id))
               and d.action is DispositionAction.ESCALATED]
        unex = [s for s in reg.statements_for(a, ctx.package_id)
                if s.examination_status in (ExaminationStatus.NOT_EXAMINED,
                                            ExaminationStatus.UNCERTAIN)]
        gate = ('<div class=note><b>Blocked.</b> '
                f'{len(pend)} findings still carry no disposition. '
                'The candidate gate holds the package here (P-8).</div>'
                if pend else
                '<div class=note><b>Ready for approval.</b> Every finding '
                'carries a disposition. Approving records your name against '
                'this package and seals the examination record.</div>')
        out = [gate, "<h2>Escalated to you</h2>"]
        out += ([finding_card(f, a, View.ATTORNEY) for f in esc]
                or ["<div class=card>Nothing was escalated.</div>"])
        if pend:
            out.append("<h2>Still open</h2>")
            out += [finding_card(f, a, View.ATTORNEY) for f in pend]
        out.append(f"<h2>What was never examined ({len(unex)})</h2>")
        out.append('<div class=note>These statements were classified as '
                   'attorney characterisation, argument or legal conclusion, '
                   'or left uncertain. The system did not assess them and '
                   'offers no view on them.</div>')
        for s in unex:
            out.append(f'<div class=card><div class=row>'
                       f'{_badge(s.examination_status)}'
                       f'<div class=stmt style="flex:1"><b>{s.statement_id}</b> '
                       f'{html.escape(s.text)}</div></div></div>')
        if not pend:
            out.append(
                '<form method=post action="/attorney_view/dispose">'
                '<input type=hidden name=subject value="__package__">'
                '<input type=hidden name=action value="approved">'
                '<button class=p style="padding:9px 18px;margin-top:10px">'
                'Approve the package</button></form>')
        return "".join(out)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, payload: bytes, code: int = 200, ctype="text/html"):
            self.send_response(code)
            self.send_header("content-type", f"{ctype}; charset=utf-8")
            self.send_header("content-length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            path = urllib.parse.urlparse(self.path).path.strip("/")
            if path in ("", View.PARALEGAL.value):
                self._send(_page("paralegal view", View.PARALEGAL, paralegal,
                                 paralegal_body()))
            elif path == View.ATTORNEY.value:
                self._send(_page("attorney view", View.ATTORNEY, attorney,
                                 attorney_body()))
            elif path == "report":
                from .report import ApprovalRequired, compose
                try:
                    text = compose(ctx=ctx, actor=attorney)
                except ApprovalRequired as exc:
                    text = str(exc)
                self._send(text.encode(), ctype="text/plain")
            else:
                self._send(b"not found", 404, "text/plain")

        def do_POST(self):
            n = int(self.headers.get("content-length", 0))
            form = urllib.parse.parse_qs(self.rfile.read(n).decode())
            view = (View.ATTORNEY if self.path.startswith("/attorney")
                    else View.PARALEGAL)
            actor = actor_for(view)
            subject = form.get("subject", [""])[0]
            action = DispositionAction(form.get("action", ["confirmed"])[0])
            writer = DispositionWriter(reg, actor, view)
            if subject == "__package__":
                writer.dispose(ctx.package_id, action,
                               reason="package approved from the attorney view",
                               new_value="approved")
                from .model import PackageStatus
                reg.packages[ctx.package_id].status = PackageStatus.APPROVED
            else:
                writer.dispose(subject, action,
                               reason=f"{action.value} from {view.value}")
            self.send_response(303)
            self.send_header("location", f"/{view.value}")
            self.end_headers()

    return HTTPServer((host, port), Handler)
