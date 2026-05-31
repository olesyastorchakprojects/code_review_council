from dataclasses import dataclass


@dataclass
class PullRequestOpenedEvent:
    repository_owner: str
    repository_name: str
    pull_request_number: int
    head_sha: str


EventPayload = PullRequestOpenedEvent


@dataclass
class EventEnvelope:
    delivery_id: str
    event_type: str
    payload: EventPayload
