"""Explicit, evidence-qualified Scheduler policies."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SchedulerPolicy:
    product: str
    version: str
    task_type: str
    evidence: str
    singleton: bool = False
    rejection_http_statuses: tuple[int, ...] = ()


# No production restrictions have been qualified yet.
# Never infer singleton behavior from a task name or one
# unsuccessful creation attempt.
QUALIFIED_POLICIES: tuple[SchedulerPolicy, ...] = ()


def policy_for(product, version, task_type):
    if not product or not version:
        return None

    matches = [
        policy for policy in QUALIFIED_POLICIES
        if policy.product == product
        and policy.version == version
        and policy.task_type == task_type
        and policy.evidence.strip()
    ]

    return matches[0] if len(matches) == 1 else None
