#!/usr/bin/env python3
"""Offline comment and DM auto-reply simulator for the fictional Sample Bistro.

Reads local JSON config and a sample inbox, classifies each item, picks the
reply template, applies the loop guard, the dedupe rule and the draft gate,
and writes the decisions to a JSON file. It never connects to an account and
never sends anything. Python 3.9+ standard library only.

Usage: python3 autoreply.py [--inbox samples/inbox.json] [--mode draft|published] [--out samples/decisions.json]
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
ESCALATE = ("complaint", "dietary", "booking", "question", "none")
TASKS = {
    "complaint": "Social complaint: reply personally",
    "dietary": "Allergy or dietary question: answer from the kitchen team",
    "booking": "Reservation or catering lead: follow up",
    "question": "General question: reply personally",
    "none": "Unclassified message: review and reply personally",
}


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def classify(text, classifier):
    lowered = text.lower()
    for cls in classifier["order"]:
        if any(k.lower() in lowered for k in classifier[cls]):
            return cls
    return "none"


def template_index(templates):
    return {t["key"]: (group, t["text"]) for group, items in templates.items()
            if not group.startswith("_") for t in items}


def pick(group, templates, item_id):
    options = templates[group]
    if len(options) == 1:
        return options[0]
    return options[sum(ord(c) for c in item_id) % len(options)]


def is_own(author, business):
    return author.strip().lstrip("@").lower() in {a.lower() for a in business["own_authors"]}


def run(inbox, business, classifier, templates, mode):
    if mode not in ("draft", "published"):
        raise ValueError("mode must be draft or published")
    live = mode == "published"
    seen = set()
    decisions = []
    for item in inbox["items"]:
        d = {
            "id": item["id"], "kind": item["kind"], "platform": item["platform"],
            "author": item["author"], "author_type": "self" if is_own(item["author"], business) else "customer",
            "text": item["text"], "class": None, "state": None, "skip_reason": None,
            "reply_key": None, "reply_text": None, "planned_reply_key": None, "planned_reply_text": None,
            "replies_sent": 0, "human_task": False, "task": None, "assignees": [],
        }
        if d["author_type"] == "self":
            d["state"], d["skip_reason"] = "skipped", "author is the business page (loop guard)"
        elif item["kind"] == "comment" and item.get("level", 1) != 1:
            d["state"], d["skip_reason"] = "skipped", "not a first-level comment"
        elif item["id"] in seen:
            d["state"], d["skip_reason"] = "skipped", "already handled (duplicate delivery)"
        else:
            seen.add(item["id"])
            cls = classify(item["text"], classifier)
            route = classifier["route"][cls]
            group = route["comment"] if item["kind"] == "comment" else route["dm"]
            chosen = pick(group, templates, item["id"])
            d["class"] = cls
            d["planned_reply_key"], d["planned_reply_text"] = chosen["key"], chosen["text"]
            if route["human"]:
                d["state"] = "escalated"
                d["human_task"] = True
                d["task"] = TASKS[cls]
                d["assignees"] = list(business["escalation_assignees"])
            else:
                d["state"] = "replied" if live else "held"
            if live:
                d["reply_key"], d["reply_text"] = chosen["key"], chosen["text"]
                d["replies_sent"] = 1
            elif d["state"] == "replied":
                d["state"] = "held"
        decisions.append(d)
    return {
        "_note": "Sample data. Decisions produced by autoreply.py for the fictional Sample Bistro.",
        "business": business["business_name"],
        "location_id": business["location_id"],
        "mode": mode,
        "decisions": decisions,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--inbox", default=os.path.join(ROOT, "samples", "inbox.json"))
    ap.add_argument("--mode", choices=("draft", "published"), default=None,
                    help="draft holds every reply; published records replies in the output only")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    business = load(os.path.join(ROOT, "config", "business.json"))
    mode = args.mode or business.get("workflow_status", "draft")
    result = run(load(args.inbox), business, load(os.path.join(ROOT, "config", "classifier.json")),
                 load(os.path.join(ROOT, "config", "templates.json")), mode)
    text = json.dumps(result, indent=2, ensure_ascii=True) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
