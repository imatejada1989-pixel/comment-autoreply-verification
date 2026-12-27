# Invariants

Sample project for the fictional Sample Bistro. All comments, replies, handles and IDs are sample data.

## Safety invariants (TLA+ model, `tla/AutoReply.tla`)

| Invariant | Meaning |
| --- | --- |
| `TypeOK` | Every variable stays within its declared type. |
| `NoDoubleReply` | No item ever receives more than one automatic reply. |
| `NoSelfReply` | An item written by the business page itself never receives a reply (loop guard). |
| `DraftSilent` | While the workflow is Draft, no customer-facing reply is sent. |
| `EscalationCovered` | Every escalated item has a human task. |
| `NegativeNeverThanked` | A complaint, dietary, booking, question or unknown item never ends in the automatic "replied" state. |
| `PositiveNotEscalated` | Only positive items end in the automatic "replied" state. |

## Liveness properties (checked with `tla/AutoReplyLive.cfg`)

| Property | Meaning |
| --- | --- |
| `EventualExit` | Every inbound item eventually leaves the inbound state: it is classified, or skipped by the loop guard. |
| `EventualHandled` | Once the workflow is published, every classified item eventually reaches `replied` or `escalated`. |

Both assume weak fairness on publishing and on each item's progress steps.

## Checker invariants (`check_invariants.py`)

| Group | Checks |
| --- | --- |
| Template copy | no banned word, no price, English only, anti-slop, length limits, apology copy on complaints, unique keys |
| Fictional identity | business is the Sample Bistro sample, location ID is a `FAKE_` placeholder, workflow saved as Draft |
| Routing table | every non-positive class escalates to a person and never uses a positive template, positive is automatic only, priority order, route targets exist |
| Classifier cases | 16 fixed messages route to the expected class |
| Stored templates | read-back matches the templates, stored copy is clean, stored objects are not live |
| Snapshots | existing workflows, scheduled posts and custom values unchanged; no new published workflow; only sample templates added |
| Decisions, draft and published | decisions are reproducible, at most one reply per item, no self reply, draft sends nothing, escalations have a task and assignees, negative classes never get a positive template, only positive items are auto-replied, skipped items send nothing, replies match the route and are stored templates, duplicates are not handled twice |

## Security checks

| Check | How it is enforced |
| --- | --- |
| No network or account access | `tests/test_no_side_effects.py` scans the Python files for network, subprocess and messaging imports. |
| No secrets, emails, phone numbers or local paths | `tests/test_no_side_effects.py` scans every text file in the project. |
| Least privilege | The simulator only reads local JSON and writes the output file named on the command line. |
| Human approval before going live | The workflow stays Draft; publishing is a separate human decision outside this project. |
