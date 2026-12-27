# Comment Autoreply Verification

An offline Python simulator and invariant checker for social media comment and DM auto-replies. It classifies each incoming comment or DM, picks the reply template for that class and channel, skips the business page's own comments and duplicate deliveries, creates a task for a person on every class except positive, and holds every reply while the workflow is in Draft. A deterministic checker then verifies the reply copy, the routing rules, the stored templates, the before-and-after snapshots and the recorded decisions.

The business is the fictional Sample Bistro. All business names, social handles, staff names, the location ID (`FAKE_LOCATION_ID_0000`), commenters, comments, DMs and reply templates in this repository are fictional sample data. The project never connects to an account, never posts or sends anything, and uses only the Python 3.9+ standard library.

- Live demo (static record of the sample run): https://imatejada1989-pixel.github.io/comment-autoreply-verification/
- Recorded checker output: [`invariant_check_output.txt`](invariant_check_output.txt)

## What it does

- Reads the sample inbox (`samples/inbox.json`) and the configuration in `config/`.
- Skips an item when its author is the business page or one of its handles (loop guard), when it is a repeat delivery of an item already handled (dedupe), or when it is a reply to another comment.
- Classifies the text with keyword lists in priority order: complaint, dietary, booking, question, positive. Anything that matches nothing is unknown.
- Picks the comment or DM template for the class. Positive items rotate through several thank-you templates, chosen deterministically from the item ID.
- Creates a human task, with fictional assignees, for complaints, dietary questions, bookings, general questions and unknown messages.
- Applies the draft gate: in Draft mode every reply is planned but held, and zero replies are recorded as sent. In simulated Published mode each handled item gets at most one recorded reply. Nothing is sent in either mode.
- Checks the result with `check_invariants.py`, which exits with code 1 on any failure.

## How it works

```
sample inbox (comments and DMs)
  -> loop guard, dedupe, first-level comments only
  -> classify: complaint > dietary > booking > question > positive > unknown
  -> pick reply template for the class and channel
  -> human task for every class except positive
  -> draft gate: hold every reply while the workflow is Draft
  -> write decisions
  -> invariant checker: copy rules, routing, stored templates, snapshots, decisions
```

The flow is specified in [`tla/AutoReply.tla`](tla/AutoReply.tla) (TLA+ model with 7 safety invariants and 2 liveness properties) and [`statechart.mmd`](statechart.mmd) (Mermaid statechart). The invariants, liveness properties and security checks are listed in [`INVARIANTS.md`](INVARIANTS.md), and the platform, content and routing constraints are in [`CONSTRAINTS.md`](CONSTRAINTS.md).

## Repository layout

| Path | Contents |
| --- | --- |
| `autoreply.py` | Offline simulator: loop guard, dedupe, classifier, template choice, human tasks, draft gate |
| `check_invariants.py` | Deterministic invariant checker, exit code 1 on any failure |
| `build_demo.py` | Builds `docs/index.html` from the recorded sample outputs |
| `run_checks.sh` | Regenerates the decisions, runs the checker and tests, rebuilds the demo |
| `config/business.json` | Fictional Sample Bistro profile, handles, staff and placeholder location ID |
| `config/classifier.json` | Keyword lists, priority order and routing table |
| `config/templates.json` | Fictional sample reply templates |
| `samples/inbox.json` | Fictional sample comments and DMs |
| `samples/decisions_draft.json`, `samples/decisions_published.json` | Recorded decisions for Draft and simulated Published mode (sample data) |
| `samples/readback/stored_templates.json` | Simulated read-back of the stored reply templates |
| `samples/snapshots/` | Fictional before-and-after snapshots of workflows, scheduled posts and custom values |
| `tla/` | TLA+ model, TLC configurations, TLC output and two mutation runs |
| `statechart.mmd` | Mermaid statechart of the flow |
| `INVARIANTS.md`, `CONSTRAINTS.md` | Invariants, liveness properties, security checks and constraints |
| `tests/` | 30 tests: classifier, simulator, checker, checker mutations, and side-effect and data scans |
| `invariant_check_output.txt`, `test-results.txt` | Recorded output of the checker and the test suite |
| `docs/index.html` | Static demo page for GitHub Pages (sample data) |

## How to run it

```bash
python3 autoreply.py --mode draft
python3 autoreply.py --mode published --out samples/decisions_published.json
```

Without `--out`, the decisions are printed as JSON. `--mode` defaults to the workflow status in `config/business.json`, which is `draft`. To try your own fictional inbox, pass `--inbox FILE` with the same shape as `samples/inbox.json`.

## How to verify it

```bash
python3 check_invariants.py
python3 check_invariants.py --verbose
python3 -m unittest discover -s tests -v
```

Or run everything, including rebuilding the demo page:

```bash
sh run_checks.sh
```

Results:

- Invariant checker: `PASS 317  FAIL 0`. See [`invariant_check_output.txt`](invariant_check_output.txt).
- Tests: 30 tests, all passing. Five of them mutate a copy of the project (a price in a template, a complaint routed to a thank-you template, a reply sent while in Draft, a changed workflow, a non-placeholder location ID) and confirm the checker fails. See [`test-results.txt`](test-results.txt).
- TLC on the TLA+ model: 7 safety invariants hold, with 1,816,912 states generated and 538,112 distinct states. With weak fairness, the 2 liveness properties also hold. See [`tla/tlc_output.txt`](tla/tlc_output.txt) and [`tla/tlc_liveness_output.txt`](tla/tlc_liveness_output.txt).
- TLC mutations: removing the draft gate violates `DraftSilent`, and removing the escalation task violates `EscalationCovered`. See [`tla/mutation_draft_gate_removed.txt`](tla/mutation_draft_gate_removed.txt) and [`tla/mutation_escalation_task_removed.txt`](tla/mutation_escalation_task_removed.txt).

To rerun TLC (needs Java):

```bash
cd tla
java -cp tla2tools.jar tlc2.TLC -deadlock -config AutoReply.cfg AutoReply.tla
java -cp tla2tools.jar tlc2.TLC -deadlock -config AutoReplyLive.cfg AutoReply.tla
```

## Recorded sample output

Sample data. Excerpt from the Draft run in [`samples/decisions_draft.json`](samples/decisions_draft.json):

```
s01  comment  sample_guest_01        positive   held       SB AR C3  replies sent: 0
s02  comment  sample_guest_02        complaint  escalated  SB AR C8  replies sent: 0  task: Social complaint: reply personally
s03  comment  sample_guest_03        dietary    escalated  SB AR C7  replies sent: 0  task: Allergy or dietary question
s04  dm       sample_guest_04        booking    escalated  SB AR D6  replies sent: 0  task: Reservation or catering lead
s08  comment  samplebistro.example   -          skipped    -         author is the business page (loop guard)
s01  comment  sample_guest_01        -          skipped    -         already handled (duplicate delivery)
```

## Sample data

Every business name, handle, staff name, ID, comment, DM and reply in this repository is fictional and was written for this sample project. No client data, account snapshots or real customer messages are included.

## Author

Ymairis Tejada
