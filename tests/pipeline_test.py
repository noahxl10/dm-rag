from engine.models import EvalCase, Message
from engine.utils import parse_time


def sample_messages() -> list[Message]:
    raw = [
        ("m1", "acme", "acme-impl", "John", "2026-05-28T09:00:00-06:00", "The SSO redirect mismatch is still the blocker for the pilot."),
        ("m2", "acme", "acme-impl", "Priya", "2026-05-28T09:04:00-06:00", "Priya owns the vendor follow-up and the target is June 14."),
        ("m3", "acme", "acme-impl", "John", "2026-05-28T09:08:00-06:00", "Risk: if SSO is not resolved, the June 15 pilot launch may move."),
        ("m4", "acme", "acme-pricing", "Maya", "2026-05-28T10:00:00-06:00", "Decision: pricing model review is postponed until finance sends margin data."),
        ("m5", "bankco", "bankco-mapping", "Jacob", "2026-05-28T09:02:00-06:00", "BankCo mapping discussion focused on hotel credit assessment fields."),
        ("m6", "acme", "acme-impl", "Evan", "2026-05-29T09:05:00-06:00", "Decision: keep the release scope limited to intake triage and exception review."),
        ("m7", "acme", "acme-impl", "Priya", "2026-05-27T16:30:00-06:00", "Action: Noah will send the integration checklist before the May 28 discussion."),
    ]
    return [Message(id=i, project_id=p, conversation_id=c, author=a, timestamp=parse_time(t), text=txt, source_uri=f"sample://{i}") for i, p, c, a, t, txt in raw]


def sample_eval_cases() -> list[EvalCase]:
    return [
        EvalCase(
            id="conversation-day-boundary",
            query="What did the Acme implementation conversation entail on May 28, 2026?",
            project_id="acme",
            conversation_id="acme-impl",
            required_terms=("SSO redirect mismatch", "Priya", "June 14", "June 15 pilot"),
            forbidden_terms=("pricing model", "hotel credit assessment", "exception review"),
            expected_chunk_ids=("chunk:acme:acme-impl:2026-05-28T15:00:00+00:00",),
            forbidden_project_ids=("bankco",),
            forbidden_conversation_ids=("acme-pricing",),
        ),
        EvalCase(
            id="same-day-project-boundary",
            query="What did BankCo discuss on May 28, 2026?",
            project_id="bankco",
            required_terms=("hotel credit assessment",),
            forbidden_terms=("SSO redirect", "pricing model"),
            forbidden_project_ids=("acme",),
        ),
        EvalCase(
            id="date-boundary-excludes-next-day",
            query="What did Acme implementation cover on May 28, 2026?",
            project_id="acme",
            conversation_id="acme-impl",
            required_terms=("SSO", "pilot"),
            forbidden_terms=("intake triage", "exception review"),
            forbidden_conversation_ids=("acme-pricing",),
        ),
    ]
