# Constraints

All names, handles and IDs in this project belong to the fictional Sample Bistro. The constraints below are the design rules the sample build follows, written from the platform behavior a comment and DM auto-reply has to respect.

## Platform and workflow constraints

| Constraint | Effect on the design |
| --- | --- |
| Workflows are saved as Draft and are never published by this project. | The draft gate holds every customer-facing reply. `samples/decisions_draft.json` records zero sends. |
| Comment triggers can be limited to first-level comments. | Replies to replies (level 2 and deeper) are skipped, so a thread does not get repeated answers. |
| A page's own comments and replies can re-enter a comment trigger. | Loop guard: any item authored by the business page or one of its handles is skipped before classification. |
| Webhook or trigger deliveries can repeat. | Dedupe: an item ID that was already handled is skipped, and a redelivery sends nothing. |
| DM replies on Meta channels are only allowed inside the 24-hour messaging window. | DM replies are limited to one automatic reply per item, and anything that needs a conversation goes to a person. |
| Some channels may not support an automated DM send action. | Items that cannot be answered automatically still create the human task, so nothing is dropped silently. |
| Existing workflows, scheduled posts and stored values must not change. | Before-and-after snapshots in `samples/snapshots/` are compared by the checker. |

## Content constraints

| Constraint | Check |
| --- | --- |
| Reply copy is English only. | `english-only` |
| Reply copy never quotes prices, discounts or "free". | `no-price` |
| Reply copy avoids filler marketing phrases and em dashes. | `anti-slop` |
| A configured banned word never appears in templates or the classifier. | `no-banned-word` |
| Comment replies stay short (150 characters or fewer); all replies 300 or fewer. | `comment-short`, `length<=300` |
| Complaints get apology copy, never a thank-you template. | `apology-on-complaint`, `never-thanks-on`, `complaint-gets-apology-copy` |
| Allergy and dietary questions are answered by a person from the kitchen team, not by an automatic claim. | `escalates-to-human:dietary` |

## Routing constraints

- First match wins, in the order complaint, dietary, booking, question, positive.
- Anything that matches no keyword is treated as unknown (`none`): neutral copy plus a human task. It is never auto-thanked.
- Only the positive class is answered automatically without a human step.
