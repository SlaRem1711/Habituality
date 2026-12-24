# habituality.

A small, journal for my group of friends who want to quit different habits together.
Write your day, turn a dial, see how everyone else is doing, Also you can press **SOS** when it gets hard (it doesnt save you but at least you get music and some breathing exercises)

![Week view, the daily dial, the month view in dark mode, and the SOS screen](docs/screenshots/overview.png)

## What it does

- **Week and month views:** tap a day to see everyone's entries, like a comment thread.
- **Write today, see all:** friends' entries and replies stay hidden until you've written your own.
  - Days up to your last entry stay open, so you don't lose what you already read.
- **A daily entry in three steps:**
  1. Clean or slipped, for each habit you follow.
  2. A 1–10 dial for how the day was.
  3. Optional tags, a formatted note and photos.
- **Reactions and comments:** quick reactions (including HHHHHHHHHHHH), or a comment with text or a photo.
  - Reply to a comment: the answers fold away under it behind a short dash line.
- **Notifications:** your round letter shows how many people commented, replied or reacted. They only show inside the app: nothing is sent through Google or Apple.
- **SOS button:** logs the urge, flashes the screen and marks the day red for everyone.
  - It starts a 10-minute breathing timer and music.
  - Friends get a live alert and can answer "I'm here".
- **Shared radio:** a playlist everyone can add songs to, with a mini-player above the tab bar.
- **What's new:** a small button next to the radio lists each update in plain words.
- **Installs like an app** on iPhone and Android: own icon, full screen (account menu → Install as an app).
- **Light and dark mode** (switch it in your account menu), made for phones first.

## How it runs

One page, `index.html`:

| Where | Data is stored in | Who can sign in |
|---|---|---|
| Self-hosted with `server.py` | SQLite + a folder for uploads | Accounts created with a one-time setup code or an invite link |
| Opened as a plain file | Nowhere | Nobody: it shows made-up example data |

`server.py` is one Python file that only uses the standard library:
- SQLite stores the data.
- Server-Sent Events push changes live to every open tab.
- Range requests let songs stream and skip.

## Self-hosting

It's built for a Proxmox container that is only reachable through Tailscale, with no open ports.
Full walkthrough: **[docs/SETUP.md](docs/SETUP.md)**

Short version (Debian or Ubuntu, as root):

```sh
apt install -y git python3
git clone https://github.com/slarem1711/habituality.git
cd habituality
sh install.sh                 # prints a one-time setup code
tailscale serve --bg 8080     # private https address inside your tailnet
```

Admin commands: `habituality invite | users | passwd NAME | bans | unban IP | backup`

## Security

- **No public door:** the server only listens on `127.0.0.1`, and Tailscale Serve is the way in. Friends get access by having the machine shared with them.
- **Accounts:** you need either the owner's one-time setup code or an invite link (one use, valid 7 days).
- **Passwords:**
  - Stored as scrypt hashes.
  - At least 12 characters.
  - Checked against about 80,000 common passwords and simple patterns (keyboard rows, number runs, your own name).
- **Blocking:** 10 wrong tries in a row from one address block it until the owner runs `habituality unban`.
- **Server-side checks:**
  - Every change is checked on the server, so you can only edit your own entries.
  - Uploads are type-checked, and SVG files aren't accepted.
  - Every change needs a custom header, which blocks requests forged from other sites (CSRF).
- **Known limit:** "write today, see all" is a rule in the page, not on the server. The page hides locked entries and replies, but the server still sends them to every signed-in friend.

## Status

Updated 24 Dec 2026 (see "What's new" in the app). The **Charts** and **Soon** tabs are placeholders.

## Tests

```sh
pip install playwright && python3 -m playwright install chromium
python3 tests/run_all.py
```

130 checks: passwords and blocking, a full two-person run in real browsers, the 23 Nov update, and replies, notifications and installing.

## Credits
- Designed and architected by me.
- Code generated with the help of [Claude](https://claude.ai) by Anthropic.
- Common-password list from [SecLists](https://github.com/danielmiessler/SecLists), MIT License (see [`licenses/`](licenses/)).
- Fonts: [Kalam](https://fonts.google.com/specimen/Kalam) and [Nunito](https://fonts.google.com/specimen/Nunito), loaded from Google Fonts (SIL Open Font License).

## License

[MIT](LICENSE)
