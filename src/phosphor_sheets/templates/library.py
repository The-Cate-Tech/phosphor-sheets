# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The list every template puts itself on."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

GROUPS = {
    "money": "Home and Money",
    "business": "Business and Work",
    "planning": "Planning and Everyday",
    "school": "School and Learning",
    "groups": "Clubs, Church and Community",
    "making": "Creators and Tech",
}
YES = ["Yes", "No"]


@dataclass(frozen=True)
class Template:
    name: str
    group: str
    about: str
    words: str                  # what else a person might call it
    sheets: Callable
    wanted: int = 0             # its place among the most wanted, 0 for not there


TEMPLATES: list[Template] = []


def template(name: str, group: str, about: str, words: str = "", wanted: int = 0):
    def keep(make):
        TEMPLATES.append(Template(name, group, about, words, make, wanted))
        return make
    return keep
