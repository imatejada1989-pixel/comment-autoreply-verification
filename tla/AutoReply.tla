---- MODULE AutoReply ----
\* Auto-reply flow for the fictional Sample Bistro sample project. No client data.
EXTENDS Naturals, FiniteSets
CONSTANTS Msgs, Classes, Authors, Kinds
VARIABLES live, st, cls, author, kind, replies, human, budget
vars == <<live, st, cls, author, kind, replies, human, budget>>
Escalate == {"complaint","dietary","booking","question","none"}
States == {"inbound","classified","replied","escalated","skipped"}

TypeOK == /\ live \in BOOLEAN
          /\ st \in [Msgs -> States]
          /\ replies \in [Msgs -> 0..3]
          /\ human \in [Msgs -> BOOLEAN]
          /\ budget \in 0..Cardinality(Msgs)

Init == /\ live \in BOOLEAN
        /\ cls \in [Msgs -> Classes]
        /\ author \in [Msgs -> Authors]
        /\ kind \in [Msgs -> Kinds]
        /\ st = [m \in Msgs |-> "inbound"]
        /\ replies = [m \in Msgs |-> 0]
        /\ human = [m \in Msgs |-> FALSE]
        /\ budget = Cardinality(Msgs)

\* our own replies / page-authored items are dropped before classification (loop guard)
SkipSelf(m) == /\ st[m] = "inbound" /\ author[m] = "self"
               /\ st' = [st EXCEPT ![m] = "skipped"]
               /\ UNCHANGED <<live, cls, author, kind, replies, human, budget>>
Classify(m) == /\ st[m] = "inbound" /\ author[m] = "customer"
               /\ st' = [st EXCEPT ![m] = "classified"]
               /\ UNCHANGED <<live, cls, author, kind, replies, human, budget>>
\* draft gate: no customer-facing send unless live
AutoReply(m) == /\ st[m] = "classified" /\ cls[m] = "positive" /\ live
                /\ replies[m] = 0 /\ budget > 0
                /\ replies' = [replies EXCEPT ![m] = 1]
                /\ budget' = budget - 1
                /\ st' = [st EXCEPT ![m] = "replied"]
                /\ UNCHANGED <<live, cls, author, kind, human>>
EscalateMsg(m) == /\ st[m] = "classified" /\ cls[m] \in Escalate
                  /\ human' = [human EXCEPT ![m] = TRUE]
                  /\ replies' = IF live /\ replies[m] = 0 THEN [replies EXCEPT ![m] = 1] ELSE replies
                  /\ st' = [st EXCEPT ![m] = "escalated"]
                  /\ UNCHANGED <<live, cls, author, kind, budget>>
\* redelivery of a webhook for an already-handled item must be a no-op (dedupe)
Redeliver(m) == /\ st[m] \in {"replied","escalated","skipped"}
                /\ UNCHANGED vars
Publish == /\ ~live /\ live' = TRUE
           /\ UNCHANGED <<st, cls, author, kind, replies, human, budget>>

Next == \/ Publish
        \/ \E m \in Msgs : SkipSelf(m) \/ Classify(m) \/ AutoReply(m) \/ EscalateMsg(m) \/ Redeliver(m)
Spec == Init /\ [][Next]_vars

NoDoubleReply == \A m \in Msgs : replies[m] <= 1
NoSelfReply   == \A m \in Msgs : author[m] = "self" => replies[m] = 0
DraftSilent   == ~live => \A m \in Msgs : replies[m] = 0
EscalationCovered == \A m \in Msgs : st[m] = "escalated" => human[m]
NegativeNeverThanked == \A m \in Msgs : (cls[m] \in Escalate) => st[m] # "replied"
PositiveNotEscalated == \A m \in Msgs : st[m] = "replied" => cls[m] = "positive"

\* liveness assumptions: publishing and each item's progress steps are weakly fair
Fairness == /\ WF_vars(Publish)
            /\ \A m \in Msgs : WF_vars(SkipSelf(m)) /\ WF_vars(Classify(m))
                                 /\ WF_vars(AutoReply(m)) /\ WF_vars(EscalateMsg(m))
LiveSpec == Spec /\ Fairness

\* liveness: every inbound item eventually leaves the inbound state (classified or skipped)
EventualExit == \A m \in Msgs : (st[m] = "inbound") ~> (st[m] # "inbound")
\* liveness: once published, every classified item eventually reaches a final state
EventualHandled == \A m \in Msgs : (live /\ st[m] = "classified") ~> (st[m] \in {"replied", "escalated"})
====
