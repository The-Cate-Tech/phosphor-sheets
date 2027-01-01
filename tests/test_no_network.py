# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""What may open a connection, and where to (PRIVACY.md)."""

import re
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent / "src" / "phosphor_sheets"
NETWORK = re.compile(r"^\s*(?:import|from)\s+(socket|ssl|urllib|http|requests|httpx|aiohttp|ftplib|smtplib|xmlrpc|websockets?)\b"
                     r"|QtNetwork|QtWebSockets|QtWebEngine|QNetworkAccessManager", re.M)


def test_only_the_link_has_a_socket():
    assert {p.relative_to(PACKAGE).as_posix() for p in PACKAGE.rglob("*.py") if NETWORK.search(p.read_text())} == {"bus.py"}


def test_the_link_is_a_unix_socket():
    text = (PACKAGE / "bus.py").read_text()
    assert "AF_INET" not in text and "AF_UNIX" in text and "0o600" in text


def test_the_browser_is_only_opened_for_the_issues_page():
    users = {p.relative_to(PACKAGE).as_posix(): p.read_text() for p in PACKAGE.rglob("*.py") if "QDesktopServices" in p.read_text()}
    assert set(users) == {"ui/main_window.py"}
    assert re.findall(r"QDesktopServices\.openUrl\(([^)]*\))", users["ui/main_window.py"]) == ["QUrl(ISSUES)"]


def test_no_web_address_but_the_issues_page():
    found = set()
    for p in PACKAGE.rglob("*.py"):
        found |= set(re.findall(r"https?://[^\s\"'{)]+", p.read_text()))
    assert found <= {"https://github.com/The-Cate-Tech/phosphor-sheets/issues", "http://openoffice.org/2001/registry", "http://www.w3.org/2001/XMLSchema",
                     "http://www.w3.org/2001/XMLSchema-instance", "http://x",
                     # names of file formats in the workbooks templates are written as; nothing is fetched from them
                     "http://openoffice.org/2004/office", "http://schemas.microsoft.com/office/excel/formula"} | {u for u in found if u.startswith("https?")}, found


def test_shim_has_no_network_code():
    shim = (PACKAGE.parent.parent / "native" / "lokshim.c").read_text()
    assert not re.search(r"<sys/socket\.h>|<netdb\.h>|<curl/|connect\s*\(|getaddrinfo", shim)


def test_the_engine_is_told_to_stay_offline():
    text = (PACKAGE / "engine" / "lok.py").read_text()
    for needed in ("ooInetProxyType", '"DisableMacrosExecution", "true"', '"DisableActiveContent", "false"', '"Link", "1"', "NO_PROXY"):
        assert needed in text
