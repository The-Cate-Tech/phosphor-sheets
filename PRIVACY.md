# Phosphor Sheets: Privacy

- **Telemetry:** none. No analytics, no crash reports, no account.
- **Network:** Sheets opens no connection to the internet and has no code that could. One file can open a connection at all, and a test fails if a second does:
  - `bus.py`: Phosphor Link, a socket file on this computer that only your account can use. Off by default, and a warning comes before it is switched on.
- **The web browser:** Help, Report a Problem opens the project's issues page in your browser. Nothing else opens it. A link in a cell is shown, not followed.
- **Updates:** only when you click Help, Check for Updates. Then the system's own package service is asked; Sheets itself asks nobody.
- **The engine:** LibreOffice's update module isn't included. Links to other files and to the web in a workbook aren't refreshed, pictures on the web aren't loaded, macros aren't run, and any web access the engine tried anyway would go to an address on this computer where nothing listens.
- **A model:** with Phosphor Link on, Phosphor Local AI can read every sheet of the open workbook. If its model runs on another computer, what it reads goes there; that is Local AI's setting, and it says so when you link an app.
- **Safety copies:** your open workbook is copied to `~/.local/state/phosphor-sheets/` while you work, readable only by you, and removed when you save or close. Workbooks with a password are never copied there. Text tables you open are copied there as UTF-8 while they are open.
- **Journal:** suggestions you applied or refused are listed in `~/.local/share/phosphor-sheets/journal.jsonl`, readable only by you: what was suggested, in words, never the cells' contents beyond what the suggestion itself named. Tools, What Models Suggested shows it.
- **Recent files:** file names only, in the settings file. Settings switches the list off.
- **Proof:** `phosphor-sheets --selftest` passes with no network at all (`unshare -rn`), and `tests/test_no_network.py` reads the source for anything that could connect. See [TESTING.md](TESTING.md).
