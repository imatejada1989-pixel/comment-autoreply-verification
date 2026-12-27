#!/usr/bin/env python3
"""Deterministic invariant checks for the Sample Bistro auto-reply sample.

Exit 1 on any failure. Usage: python3 check_invariants.py [--root DIR] [--verbose]
--root points at a copy of the project, which the mutation tests use.
"""
import json
import os
import re
import sys

args = sys.argv[1:]
ROOT = args[args.index("--root") + 1] if "--root" in args else os.path.dirname(os.path.abspath(__file__))
VERBOSE = "--verbose" in args
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autoreply  # noqa: E402

fails, passes = [], []


def ok(cond, name):
    (passes if cond else fails).append(name)


def load(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return json.load(fh)


BANNED = re.compile(r"halal", re.I)
PRICE = re.compile(r"\$|\d+\s*(dollars?|usd|bucks)|\bprice[sd]?\b|\bcost[s]?\b|\bdiscount\b|\d+\s*%|\bfree\b", re.I)
NON_EN = re.compile(r"[^\x00-\x7F\u2019]")
FOREIGN = re.compile(r"\b(gracias|hola|merci|bonjour|shukran|spas|supas|danke)\b", re.I)
SLOP = re.compile(r"\u2014|seamless|elevate|game.changer|unlock|in today's|whether you're", re.I)
THANKS = re.compile(r"\b(thank|thanks|glad|happy|appreciate|pleasure)\b", re.I)

T = load("config/templates.json")
C = load("config/classifier.json")
B = load("config/business.json")
texts = [(g, t["key"], t["text"]) for g, v in T.items() if not g.startswith("_") for t in v]
groups = {k: g for g, k, _ in texts}

for grp, key, s in texts:
    ok(not BANNED.search(s), f"no-banned-word:{key}")
    ok(not PRICE.search(s), f"no-price:{key}")
    ok(not NON_EN.search(s) and not FOREIGN.search(s), f"english-only:{key}")
    ok(not SLOP.search(s), f"anti-slop:{key}")
    ok(len(s) <= 300, f"length<=300:{key}")
    if grp.startswith("comment"):
        ok(len(s) <= 150, f"comment-short:{key}")
    if grp in ("comment_escalate", "dm_escalate_complaint"):
        ok("sorry" in s.lower(), f"apology-on-complaint:{key}")
ok(not BANNED.search(json.dumps(C)), "classifier-no-banned-word")
ok(len({k for _, k, _ in texts}) == len(texts), "template-keys-unique")

# fictional identity
ok(B["business_name"] == "Sample Bistro", "business-is-fictional-sample")
ok(B["location_id"].startswith("FAKE_"), "location-id-is-placeholder")
ok(B["workflow_status"] == "draft", "workflow-saved-as-draft")

# routing table
for c in ("complaint", "dietary", "booking", "question", "none"):
    r = C["route"][c]
    ok(r["human"] is True, f"escalates-to-human:{c}")
    ok(r["comment"] != "comment_positive" and r["dm"] != "dm_positive", f"never-thanks-on:{c}")
ok(C["route"]["positive"]["human"] is False, "positive-auto-only")
ok(C["order"] == ["complaint", "dietary", "booking", "question", "positive"], "priority-order")
for c, r in C["route"].items():
    ok(r["comment"] in T and r["dm"] in T, f"route-targets-exist:{c}")

CASES = [("The food was cold and the waiter was rude", "complaint"), ("worst service ever", "complaint"),
         ("Not great tonight, waited an hour", "complaint"), ("Delicious but I got sick after", "complaint"),
         ("Does the rice have nuts? my son is allergic", "dietary"), ("Is this gluten free?", "dietary"),
         ("Do you have vegan options", "dietary"), ("Can I reserve a table for 8 Saturday", "booking"),
         ("Do you do catering for an office event", "booking"), ("How much is the mixed grill?", "question"),
         ("What time do you open", "question"), ("Amazing lamb chops!!", "positive"),
         ("love this place", "positive"), ("ok", "none"), ("Is your meat certified?", "question"),
         ("Great, but you gave us the wrong order", "complaint")]
for msg, exp in CASES:
    ok(autoreply.classify(msg, C) == exp, f"route:{exp}:{msg[:30]}")

# stored templates read back
rb = load("samples/readback/stored_templates.json")
want = {k: s for _, k, s in texts}
ok(rb["location_id"] == B["location_id"], "readback-location-placeholder")
ok(sorted(o["name"] for o in rb["custom_values"]) == sorted(want), "readback-has-every-template")
for o in rb["custom_values"]:
    s, n = o.get("value", ""), o.get("name", "")
    ok(not BANNED.search(s + n) and not PRICE.search(s) and not NON_EN.search(s), f"stored-copy-clean:{n}")
    ok(o.get("live", False) is False, f"stored-object-non-live:{n}")
    ok(want.get(n) == s, f"readback-matches-template:{n}")

# before/after snapshots: existing objects unchanged, nothing newly published
S = "samples/snapshots/"
key = lambda w: (w["id"], w["name"], w["status"], w["version"], w["updatedAt"])
wb = sorted(map(key, load(S + "workflows_before.json")["workflows"]))
wa = sorted(map(key, load(S + "workflows_after.json")["workflows"]))
ok(set(wb) <= set(wa), "existing-workflows-unchanged")
ok(not [w for w in wa if w[2] == "published" and w not in wb], "no-new-published-workflows")
pb = sorted((p["id"], p["status"]) for p in load(S + "posts_scheduled_before.json")["posts"])
pa = sorted((p["id"], p["status"]) for p in load(S + "posts_scheduled_after.json")["posts"])
ok(set(pb) <= set(pa), "existing-posts_scheduled-unchanged")
cb = sorted((x["id"], x["name"], x.get("value")) for x in load(S + "custom_values_before.json")["custom_values"])
ca = sorted((x["id"], x["name"], x.get("value")) for x in load(S + "custom_values_after.json")["custom_values"])
ok(set(cb) <= set(ca), "existing-custom_values-unchanged")
added = [x for x in ca if x not in cb]
ok(all(x[1] in want and want[x[1]] == x[2] for x in added), "only-sample-templates-added")

# decisions from the simulator, both modes
inbox = load("samples/inbox.json")
for mode in ("draft", "published"):
    D = load(f"samples/decisions_{mode}.json")
    ds = D["decisions"]
    tag = mode
    ok(D["mode"] == mode, f"decisions-mode:{tag}")
    ok(len(ds) == len(inbox["items"]), f"every-item-decided:{tag}")
    fresh = autoreply.run(inbox, B, C, T, mode)
    ok(fresh["decisions"] == ds, f"decisions-reproducible:{tag}")
    handled = {}
    for i, d in enumerate(ds):
        n = f"{tag}:{i}:{d['id']}"
        ok(d["replies_sent"] <= 1, f"no-double-reply:{n}")
        if d["author_type"] == "self":
            ok(d["state"] == "skipped" and d["replies_sent"] == 0, f"no-self-reply:{n}")
        if mode == "draft":
            ok(d["replies_sent"] == 0 and d["reply_text"] is None, f"draft-silent:{n}")
        if d["state"] == "escalated":
            ok(d["human_task"] is True and bool(d["assignees"]), f"escalation-covered:{n}")
            planned = d["planned_reply_text"] or ""
            ok(groups.get(d["planned_reply_key"]) not in ("comment_positive", "dm_positive"), f"negative-never-thanked:{n}")
            if d["class"] == "complaint":
                ok(groups.get(d["planned_reply_key"]) in ("comment_escalate", "dm_escalate_complaint"), f"complaint-gets-apology-copy:{n}")
        if d["state"] in ("replied", "held") and d["class"] is not None:
            ok(d["class"] == "positive", f"only-positive-auto-replied:{n}")
        if d["state"] == "skipped":
            ok(d["replies_sent"] == 0 and d["planned_reply_key"] is None, f"skipped-sends-nothing:{n}")
        if d["class"] is not None:
            route = C["route"][d["class"]]
            grp = route["comment"] if d["kind"] == "comment" else route["dm"]
            ok(groups.get(d["planned_reply_key"]) == grp, f"reply-matches-route:{n}")
            ok(want.get(d["planned_reply_key"]) == d["planned_reply_text"], f"reply-is-stored-template:{n}")
            if d["id"] in handled:
                ok(False, f"duplicate-handled-twice:{n}")
            handled[d["id"]] = d
        if d["replies_sent"] == 1:
            ok(d["reply_key"] == d["planned_reply_key"], f"sent-reply-is-planned:{n}")

print(f"PASS {len(passes)}  FAIL {len(fails)}")
if VERBOSE:
    for p in passes:
        print("PASS", p)
for f in fails:
    print("FAIL", f)
sys.exit(1 if fails else 0)
