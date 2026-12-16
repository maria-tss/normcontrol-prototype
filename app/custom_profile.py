"""Small, explicit import schema for supported deterministic rules."""
from __future__ import annotations

import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator

from app.resolver import key_for, resolve_layers

MAX_PROFILE_BYTES = 64 * 1024
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Id = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,47}$")]


class RuleBase(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: Id
    title: Label
    clause: Label
    category: Label = "Оформление"
    severity: Literal["error", "warning"] = "warning"
    fixable: Literal[False] = False


class Page(RuleBase):
    kind: Literal["page"]
    width: Annotated[float, Field(gt=0, le=500)]
    height: Annotated[float, Field(gt=0, le=1000)]


class Margin(RuleBase):
    kind: Literal["margin"]
    field: Literal["left_margin", "right_margin", "top_margin"]
    mm: Annotated[float, Field(ge=0, le=100)]
    fixable: bool = False


class Heading(RuleBase):
    kind: Literal["heading"]
    text: Label


class Duplicate(RuleBase):
    kind: Literal["duplicate_heading"]


class Figure(RuleBase):
    kind: Literal["figure_caption"]


class TableColumns(RuleBase):
    kind: Literal["table_columns"]
    columns: Annotated[int, Field(ge=1, le=63)]


class TableHeader(RuleBase):
    kind: Literal["table_header_row"]


class BodyStyle(RuleBase):
    kind: Literal["body_style"]
    style: Label


class BodySpacing(RuleBase):
    kind: Literal["body_spacing"]
    multiple: Annotated[float, Field(ge=0.5, le=4)]


class BodyFirstLine(RuleBase):
    kind: Literal["body_first_line"]
    mm: Annotated[float, Field(ge=0, le=50)]


class ListNumbering(RuleBase):
    kind: Literal["list_numbering"]


Rule = Annotated[Page | Margin | Heading | Duplicate | Figure | TableColumns | TableHeader | BodyStyle | BodySpacing | BodyFirstLine | ListNumbering,
                 Field(discriminator="kind")]


class ImportedProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: Id
    title: Label
    version: Id = "1.0"
    description: Annotated[str, StringConstraints(max_length=400)] = "Профиль загружен пользователем."
    rules: Annotated[list[Rule], Field(min_length=1, max_length=30)]

    @model_validator(mode="after")
    def unique_rules(self):
        ids, targets = set(), set()
        for rule in self.rules:
            target = key_for(rule.model_dump())
            if rule.id in ids:
                raise ValueError(f"Повторяется ID правила {rule.id}.")
            if target in targets:
                raise ValueError(f"В одном профиле два правила проверяют одну область: {rule.title}.")
            ids.add(rule.id)
            targets.add(target)
        return self


class ProfileError(ValueError):
    def __init__(self, errors: list[dict]):
        self.errors = errors


def reject_duplicate_keys(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"Повторяется поле JSON: {key}")
        out[key] = value
    return out


def resolve_imported(raw: str) -> dict:
    if len(raw.encode("utf-8")) > MAX_PROFILE_BYTES:
        raise ProfileError([{"path": "Профиль", "message": "Допустимый размер JSON: до 64 КБ."}])
    try:
        data = json.loads(raw, object_pairs_hook=reject_duplicate_keys)
    except json.JSONDecodeError as exc:
        raise ProfileError([{"path": f"Строка {exc.lineno}, столбец {exc.colno}",
                             "message": "Не удалось разобрать JSON."}]) from exc
    except (ValueError, RecursionError) as exc:
        raise ProfileError([{"path": "Профиль", "message": str(exc)[:180]}]) from exc
    try:
        p = ImportedProfile.model_validate(data)
    except ValidationError as exc:
        errors = [{"path": ".".join(map(str, err["loc"])) or "Профиль",
                   "message": err["msg"].removeprefix("Value error, ")}
                  for err in exc.errors(include_input=False, include_context=False, include_url=False)]
        raise ProfileError(errors) from exc
    profile = p.model_dump()
    resolved = resolve_layers("custom", profile["title"], profile["description"], [profile])
    resolved["profile_id"] = p.id
    resolved["profile_version"] = p.version
    return resolved
