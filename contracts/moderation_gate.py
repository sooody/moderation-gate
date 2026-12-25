# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""
ModerationGate - content moderation decisions a contract can actually read.

Every community ends up with the same argument: a post gets taken down,
the author says the rules do not cover it, a moderator says they do, and
nobody outside the mod chat can check who is right. If rewards, payouts
or posting rights hang off that decision, "trust the mod" is doing a lot
of quiet work.

ModerationGate moves the decision itself on-chain:

1. Anyone opens a case: the public URL of the content in question and
   the community policy it should be judged against. The policy text is
   pinned into the case, so it cannot be quietly edited afterwards to
   fit the outcome.
2. Anyone triggers moderation. Validators fetch the page themselves and
   judge it against that pinned policy.
3. The verdict - ALLOW, FLAG or REMOVE - is stored with the case. A
   rewards contract, a forum frontend or a reputation system can read
   `get_verdict(case_id)` and act on it without trusting one moderator.

Three verdicts, not two, on purpose. Plenty of real content sits in a
grey area, and forcing validators into allow/remove on a grey case just
turns the result into a coin flip. FLAG means "a human should look at
this" and lets integrating contracts hold a payout instead of releasing
or confiscating it on shaky ground.

This is not a general fact checker. It answers one narrow question -
does this page break this policy - which is exactly the question
communities keep re-implementing badly in private chats.
"""

from dataclasses import dataclass

from genlayer import *


@allow_storage
@dataclass
class Case:
    id: u256
    requester: Address
    content_url: str
    policy: str
    note: str
    status: str  # "pending" | "decided"
    verdict: str  # "" | "ALLOW" | "FLAG" | "REMOVE"
    created_at: str
    decided_at: str


class ModerationGate(gl.Contract):
    cases: TreeMap[u256, Case]
    next_id: u256
    total_decided: u256

    def __init__(self):
        self.next_id = u256(1)
        self.total_decided = u256(0)

    # ------------------------------------------------------------------
    # Open a moderation case. The policy is pinned here: whatever text
    # goes in is the text validators judge against, even if the
    # community later rewrites its rules page.
    # ------------------------------------------------------------------
    @gl.public.write
    def open_case(self, content_url: str, policy: str, note: str) -> u256:
        url = content_url.strip()
        if not (url.startswith("https://") or url.startswith("http://")):
            raise Exception("content_url must be a public http(s) URL")
        if len(policy.strip()) < 40:
            raise Exception(
                "policy is too short - spell out what is allowed, what "
                "gets removed, and what should be flagged for a human"
            )

        case_id = self.next_id
        self.next_id = u256(int(self.next_id) + 1)
        self.cases[case_id] = Case(
            id=case_id,
            requester=gl.message.sender_address,
            content_url=url,
            policy=policy,
            note=note,
            status="pending",
            verdict="",
            created_at=str(gl.message_raw["datetime"]),
            decided_at="",
        )
        return case_id

    # ------------------------------------------------------------------
    # Decide a pending case. Validators fetch the content page and
    # judge it against the pinned policy. Only the verdict word comes
    # out of the non-deterministic block, so strict_eq can converge.
    # ------------------------------------------------------------------
    @gl.public.write
    def moderate_case(self, case_id: u256) -> str:
        if case_id not in self.cases:
            raise Exception("case not found")
        case = self.cases[case_id]
        if case.status != "pending":
            raise Exception("case is already decided")

        url = case.content_url
        policy = case.policy
        note = case.note

        def judge() -> str:
            page = gl.nondet.web.render(url, mode="text")
            task = f"""You are a content moderator applying a written community policy.

Community policy (pinned when this case was opened):
{policy}

Reporter note (context only, not evidence):
{note}

Content under review, fetched from {url}:
{page[:8000]}

Decide using ONLY the policy and the content above:
- ALLOW if the content clearly complies with the policy.
- REMOVE if the content clearly breaks the policy.
- FLAG if it is borderline, the policy does not clearly cover it, or
  the fetched content is too thin to judge.

Do not invent rules that are not in the policy. When in doubt, FLAG
rather than guessing.

Respond with exactly one word: ALLOW, FLAG, or REMOVE. No other text."""
            answer = str(gl.nondet.exec_prompt(task)).upper()
            if "REMOVE" in answer:
                return "REMOVE"
            if "ALLOW" in answer:
                return "ALLOW"
            return "FLAG"

        verdict = gl.eq_principle.strict_eq(judge)

        case.status = "decided"
        case.verdict = verdict
        case.decided_at = str(gl.message_raw["datetime"])
        self.cases[case_id] = case
        self.total_decided = u256(int(self.total_decided) + 1)
        return verdict

    # ------------------------------------------------------------------
    # Views - what a rewards contract or forum frontend would read.
    # ------------------------------------------------------------------
    @gl.public.view
    def get_case(self, case_id: u256) -> dict:
        if case_id not in self.cases:
            raise Exception("case not found")
        c = self.cases[case_id]
        return {
            "id": int(c.id),
            "requester": c.requester.as_hex,
            "content_url": c.content_url,
            "policy": c.policy,
            "note": c.note,
            "status": c.status,
            "verdict": c.verdict,
            "created_at": c.created_at,
            "decided_at": c.decided_at,
        }

    @gl.public.view
    def get_verdict(self, case_id: u256) -> str:
        """'' while pending, else ALLOW / FLAG / REMOVE."""
        if case_id not in self.cases:
            raise Exception("case not found")
        return self.cases[case_id].verdict

    @gl.public.view
    def list_cases(self) -> list:
        return [self.get_case(case_id) for case_id in self.cases.keys()]

    @gl.public.view
    def stats(self) -> dict:
        return {
            "cases_opened": int(self.next_id) - 1,
            "cases_decided": int(self.total_decided),
        }
