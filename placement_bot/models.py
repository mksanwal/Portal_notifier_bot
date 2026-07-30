from dataclasses import dataclass


@dataclass(frozen=True)
class Attachment:
    name: str
    url: str


@dataclass(frozen=True)
class Notice:
    external_id: str
    title: str
    url: str
    content: str
    attachments: tuple[Attachment, ...] = ()
