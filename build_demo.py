#!/usr/bin/env python3
"""Builds the static demo page docs/index.html from the recorded sample outputs.

Usage: python3 build_demo.py
"""
import html
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))


def load(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return json.load(fh)


def e(x):
    return html.escape("" if x is None else str(x))


def checker_lines():
    p = subprocess.run([sys.executable, os.path.join(ROOT, "check_invariants.py"), "--verbose"],
                       capture_output=True, text=True, cwd=ROOT)
    return p.returncode, p.stdout.strip().splitlines()


GROUPS = [
    ("Template copy", ("no-banned-word", "no-price", "english-only", "anti-slop", "length<=300", "comment-short",
                       "apology-on-complaint", "classifier-no-banned-word", "template-keys-unique")),
    ("Fictional identity", ("business-is-fictional-sample", "location-id-is-placeholder", "workflow-saved-as-draft")),
    ("Routing table", ("escalates-to-human", "never-thanks-on", "positive-auto-only", "priority-order", "route-targets-exist")),
    ("Classifier cases", ("route:",)),
    ("Stored templates read-back", ("readback-", "stored-")),
    ("Before-and-after snapshots", ("existing-", "no-new-published", "only-sample-templates-added")),
    ("Decisions", ("decisions-mode", "every-item-decided", "decisions-reproducible", "no-double-reply", "no-self-reply",
                   "draft-silent", "escalation-covered", "negative-never-thanked", "complaint-gets-apology-copy",
                   "only-positive-auto-replied", "skipped-sends-nothing", "reply-matches-route",
                   "reply-is-stored-template", "duplicate-handled-twice", "sent-reply-is-planned")),
]


def group_of(name):
    for g, prefixes in GROUPS:
        if name.startswith(prefixes):
            return g
    return "Other"


def decision_rows(decisions, mode):
    rows = []
    for d in decisions:
        if d["state"] == "skipped":
            reply = "<span class=\"muted\">No reply</span>"
            outcome = "Skipped: " + e(d["skip_reason"])
        else:
            reply = f"<code>{e(d['planned_reply_key'])}</code> {e(d['planned_reply_text'])}"
            if d["state"] == "held":
                outcome = "Held: workflow is Draft, positive reply waits"
            elif d["state"] == "replied":
                outcome = "Replied automatically (simulated)"
            else:
                outcome = "Escalated: " + e(d["task"])
            if d["state"] == "escalated" and d["planned_reply_key"]:
                outcome += "; neutral or apology reply " + ("held (Draft)" if mode == "draft" else "recorded (simulated)")
        human = "Yes" if d["human_task"] else "No"
        rows.append(
            f"<tr><td>{e(d['id'])}</td><td>{e(d['kind'])}, {e(d['platform'])}</td><td>{e(d['author'])}</td>"
            f"<td>{e(d['text'])}</td><td>{e(d['class'] or '-')}</td><td>{reply}</td>"
            f"<td>{outcome}</td><td>{human}</td><td>{d['replies_sent']}</td></tr>")
    return "\n".join(rows)


def main():
    draft = load("samples/decisions_draft.json")
    published = load("samples/decisions_published.json")
    templates = load("config/templates.json")
    code, lines = checker_lines()
    summary = lines[0]
    checks = [l.split(" ", 1)[1] for l in lines[1:]]
    statuses = [l.split(" ", 1)[0] for l in lines[1:]]
    counts = {}
    for st, name in zip(statuses, checks):
        g = group_of(name)
        c = counts.setdefault(g, [0, 0])
        c[0 if st == "PASS" else 1] += 1

    group_rows = "\n".join(
        f"<tr><td>{e(g)}</td><td>{counts[g][0]}</td><td>{counts[g][1]}</td>"
        f"<td class=\"{'pass' if counts[g][1] == 0 else 'fail'}\">{'Pass' if counts[g][1] == 0 else 'Fail'}</td></tr>"
        for g, _ in GROUPS + [("Other", ())] if g in counts)
    check_rows = "\n".join(
        f"<tr><td class=\"{'pass' if st == 'PASS' else 'fail'}\">{e(st.title())}</td><td>{e(group_of(n))}</td><td><code>{e(n)}</code></td></tr>"
        for st, n in zip(statuses, checks))
    tpl_rows = "\n".join(
        f"<tr><td><code>{e(t['key'])}</code></td><td>{e(g.replace('_', ' '))}</td><td>{e(t['text'])}</td></tr>"
        for g, v in templates.items() if not g.startswith("_") for t in v)

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Comment Autoreply Verification: sample run</title>
<style>
body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; color: #1f2328; margin: 0; background: #ffffff; line-height: 1.5; }}
main {{ max-width: 1180px; margin: 0 auto; padding: 32px 20px 48px; }}
h1 {{ font-size: 28px; margin: 0 0 8px; }}
h2 {{ font-size: 20px; margin: 32px 0 12px; border-bottom: 1px solid #d0d7de; padding-bottom: 6px; }}
.note {{ background: #f6f8fa; border: 1px solid #d0d7de; border-radius: 6px; padding: 10px 14px; }}
.muted {{ color: #57606a; font-size: 14px; }}
table {{ border-collapse: collapse; width: 100%; font-size: 14px; margin: 8px 0 12px; }}
th, td {{ border: 1px solid #d0d7de; padding: 6px 8px; text-align: left; vertical-align: top; }}
th {{ background: #f6f8fa; }}
.pass {{ color: #1a7f37; font-weight: 600; white-space: nowrap; }}
.fail {{ color: #cf222e; font-weight: 600; white-space: nowrap; }}
code {{ font-size: 13px; }}
ol.flow {{ padding-left: 22px; }}
a {{ color: #0969da; }}
details summary {{ cursor: pointer; }}
.scroll {{ overflow-x: auto; }}
</style>
</head>
<body>
<main>
<h1>Comment Autoreply Verification</h1>
<p>Static record of the offline auto-reply simulator and the invariant checker, run on a fictional sample inbox. The page does not run the simulator.</p>
<p class="note"><b>Sample data.</b> Sample Bistro, its social handles, staff names, location ID (<code>FAKE_LOCATION_ID_0000</code>), commenters, comments, DMs and reply templates on this page are fictional sample data. Nothing was posted, sent or connected to any account.</p>
<p class="muted">Source code: <a href="https://github.com/imatejada1989-pixel/comment-autoreply-verification">github.com/imatejada1989-pixel/comment-autoreply-verification</a></p>

<h2>Flow</h2>
<ol class="flow">
<li>A social comment or DM arrives.</li>
<li>Loop guard and dedupe: skip items written by the business page, repeat deliveries, and replies to replies.</li>
<li>Classify the text: complaint, dietary, booking, question, positive, or unknown. First match wins.</li>
<li>Pick the reply template for the class and channel.</li>
<li>Every class except positive creates a task for a person.</li>
<li>Draft gate: while the workflow is Draft, every reply is held. Nothing is sent.</li>
<li>The invariant checker verifies the templates, routing, stored values, snapshots and decisions.</li>
</ol>

<h2>Sample inbox, workflow in Draft (default)</h2>
<p class="muted">Sample data. {len(draft['decisions'])} inbox entries, including one comment from the business page, one duplicate delivery and one second-level comment.</p>
<div class="scroll"><table>
<tr><th>ID</th><th>Type</th><th>Author</th><th>Sample comment or DM</th><th>Class</th><th>Chosen reply</th><th>Outcome</th><th>Human task</th><th>Replies sent</th></tr>
{decision_rows(draft['decisions'], 'draft')}
</table></div>

<h2>Same inbox, simulated Published mode</h2>
<p class="muted">Sample data. Published mode only records what would be sent in the output file. It does not send anything. Each handled item gets at most one reply.</p>
<div class="scroll"><table>
<tr><th>ID</th><th>Type</th><th>Author</th><th>Sample comment or DM</th><th>Class</th><th>Chosen reply</th><th>Outcome</th><th>Human task</th><th>Replies sent</th></tr>
{decision_rows(published['decisions'], 'published')}
</table></div>

<h2>Reply templates</h2>
<div class="scroll"><table>
<tr><th>Key</th><th>Group</th><th>Sample reply text</th></tr>
{tpl_rows}
</table></div>

<h2>Invariant check results</h2>
<p><code>python3 check_invariants.py</code>: <b class="{'pass' if code == 0 else 'fail'}">{e(summary)}</b></p>
<table>
<tr><th>Check group</th><th>Passed</th><th>Failed</th><th>Result</th></tr>
{group_rows}
</table>
<details>
<summary>Show all {len(checks)} individual checks</summary>
<div class="scroll"><table>
<tr><th>Status</th><th>Group</th><th>Check</th></tr>
{check_rows}
</table></div>
</details>

<h2>Model checking</h2>
<p>The TLA+ model <code>tla/AutoReply.tla</code> was checked with TLC: 7 safety invariants and 2 liveness properties, with no errors found across 538,112 distinct states. Two deliberate mutations (draft gate removed, escalation task removed) were each caught. See the <code>tla/</code> folder.</p>
</main>
</body>
</html>
"""
    out = os.path.join(ROOT, "docs", "index.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(page)
    print(f"wrote docs/index.html ({len(page)} bytes), checker: {summary}")
    return 0 if code == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
