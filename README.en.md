# Albion Guild Kit

[中文](README.md) | English

A guild management system for *Albion Online*: KOOK / Discord bots, an admin panel and a member website.

**Status: beta.** This was extracted from a system that one guild on the Asia server has used for a long time. The open-source version has not yet been run end to end against a real KOOK or Discord server, or on Linux. Try `main.py demo` first, then connect your own guild.

**Two things to know before you start**

- **KOOK is currently required.** The admin panel and the member website are started by the KOOK bot process, so a Discord-only guild cannot run the full system yet. Discord works as a second bot alongside it. ([KOOK](https://www.kookapp.cn) is a voice and chat app similar to Discord.)
- **Not everything is in English.** The member website has six languages and the admin panel has Chinese and English. Console messages, code comments and most bot commands are Chinese only. Account binding (`/bind`, `/bindstatus`, `/unbind`, `/bindhelp`) and website access on Discord (`/website`, `/activate`, `/resetpassword`) have English commands.

## Features

- **MASS (group events):** publish events, let members pick a slot, arrange parties, check attendance, archive the result
- **Regear:** requests based on official death records, review, price reference, regear chests
- **Battle reports:** automatic sync of guild battles, merged battles, kill records
- **Ledger:** guild coin, attendance rewards, siphoned energy
- **Members:** roster sync, character binding, website accounts
- **More:** VOD reviews, auctions, giveaways, battle cards, voice statistics
- **Guild Island:** a 3D island version of the member website. Click a building to open a feature, or ride a dragon, race a boat around the island, ride the sky waterway and surf. The boat race has a guild leaderboard. Flags and signs show your guild's English name
- **Languages:** the member website supports Simplified Chinese, Traditional Chinese, English, Thai, Korean and Vietnamese

## Try the demo (no token needed)

You need Python 3.11 or newer.

Windows:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py demo
```

Linux:

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py demo
```

The console prints two addresses and a login, in Chinese:

- `后台` is the admin panel address. Use the button in its top bar to switch to English.
- `成员站登录` is the member website login. The character name is `Aria`, and the 6-digit number after `密码` is the password. It changes on every start.

The member website is at `http://127.0.0.1:8788`. All members and battles in the demo are fictional. After logging in, choose Guild Island, or open `/island/` directly.

![Guild Island](web/icons/VERSION_ISLAND.png)

## Set it up for your guild

The commands below assume the virtual environment is active (`.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on Linux).

1. Copy `config.example.toml` to `config.toml` and fill in your guild name, region (`asia`, `europe` or `americas`) and display names. To find your guild ID:

   `python tools/find_guild.py "Your Guild" europe`

2. Create a bot in the [KOOK developer center](https://developer.kookapp.cn), set its connection mode to WebSocket, and save the token as a single line in `secrets/kook.token`. On Linux, also run `chmod 600 secrets/kook.token`.

   Put your KOOK server ID in `[kook] server_id`. To copy it, turn on developer mode in KOOK's settings and right-click the server icon. **This is required:** the bot only accepts commands from this server, so nobody can use it by inviting it to another one.

3. Run `python main.py check`. If it reports no problems, run `python main.py run`.
4. Open the admin panel with the shortcut `data/打开公会后台.url`. It only works on the same machine. Sync the guild roster first.
5. To add Discord, create a bot in the [Discord developer portal](https://discord.com/developers/applications) and turn on **Message Content Intent**. Save its token in a file such as `secrets/discord.token`, fill in `[discord]` in `config.toml`, then run `python main.py discord` in a second window.

## Run it on a server

Both websites listen on `127.0.0.1` only, so put an HTTPS reverse proxy such as nginx in front of them. Send the member domain to port 8788 and the admin domain to port 8765. The proxy must **overwrite** these request headers, not append to them:

```
proxy_set_header Host $host;
proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-For $remote_addr;
```

Then fill in `admin_url` and `member_url` in `config.toml`.

## Data and security

- All data is in `data/`. Back it up every day.
- `config.toml`, `secrets/` and `data/` are in `.gitignore`. Do not commit them or share them.
- Please do not report security problems in public issues. Use Security → Report a vulnerability in this repository.

## Known limitations

- Only the Asia server has had long real-world use. The Europe and Americas endpoints are configured but untested.
- Attendance counts large guild fights only: at least 100 players in the battle and at least 20 from your guild. Change this in `app/zvz_policy.py`.
- Guild Island is desktop only and needs a graphics card with WebGL 2. Phones and tablets get the classic site. Boat race times are reported by the browser, so treat the leaderboard as fun and do not pay rewards from it.
- The role, regear and reward rules come from one guild's habits and may not suit yours.

## Tests

`python tools/run_tests.py`

## License

The code is licensed under [GNU AGPL-3.0](LICENSE). You may use, modify and distribute it. If you run a modified version as a website or bot for other people, you must also offer them your modified source code.

Third-party code, fonts, game assets and data services are not covered by this license. See [NOTICE.md](NOTICE.md) (in Chinese). This project is not affiliated with or endorsed by Sandbox Interactive.
