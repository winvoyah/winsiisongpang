# Regime bot (paper trading only)

A small Python bot that reads the market first and trades second. Every day after the close it:

1. Puts each of 6 index funds (3 US, 3 Canadian) into one of 4 **regimes**: CALM, RANGING, NERVOUS or FREE FALL.
2. Runs the one strategy made for that regime.
3. Checks the **emergency brake** before every single order.
4. Trades **pretend money** in a built-in simulator. There is no broker connection, no API keys, and no code for real money.

**Start here:** the result of the exam is in [results/exam.md](results/exam.md). If it says FAIL, the bot refuses to trade.

## The files you can read

| File | What it is |
|---|---|
| [config.yaml](config.yaml) | Every setting, in plain English. The bot changes it only when you approve an idea. |
| [REDESIGN.md](REDESIGN.md) | Why v1 failed and what v2 changed (written before v2 was tested) |
| [strategies/calm.py](src/regimebot/strategies/calm.py) | CALM: stay invested in the uptrend, trailing stop |
| [strategies/ranging.py](src/regimebot/strategies/ranging.py) | RANGING: stay invested while above the 200-day average |
| [strategies/nervous.py](src/regimebot/strategies/nervous.py) | NERVOUS: half size, wider stop, stricter entry |
| [strategies/free_fall.py](src/regimebot/strategies/free_fall.py) | FREE FALL: sell that fund and step aside |
| [risk.py](src/regimebot/risk.py) | The emergency brake rules |
| [results/exam.md](results/exam.md) | The walk-forward exam table against buy-and-hold (v1's is results/exam_v1.md) |
| CHANGELOG.md | Every settings change, with date and reason (created on the server) |

Each strategy file starts with its exact entry, exit, stop and size rules in plain English.

## The emergency brake

Before every order: drawdown under 15%, today's loss under 3%, at most 3 positions, a stop attached,
price data no older than 2 bars. Any failure cancels orders, sells everything at the next open, pauses
the bot and sends you a Telegram message. At 15% the bot stays OFF until you type `regimebot restart`
on the server yourself. Telegram cannot switch it back on.

## The exam

Real daily prices (Yahoo Finance) since 2012. For each year from 2016 to today: tune 2 settings on the
3 years before it, then trade that year unseen, with commission and slippage. The bot must beat simply
holding all 6 funds on BOTH Sharpe and max drawdown in more than half of the years. It runs
automatically on GitHub every time the code or settings change (Actions tab, "Exam").

Safety tests run first: the brake rules, "changing the future must not change past regimes" (no peeking),
and "costs make results worse".

## Running it on a server (only after the exam says PASS)

These steps cost about $6/month (an estimate) and take about 20 minutes. Copy-paste only.

1. **Telegram bot.** In Telegram, message `@BotFather`, send `/newbot`, follow the prompts, and keep the
   token it gives you private. Then message your new bot once, and message `@userinfobot` to get your chat id.
2. **Server.** Create the smallest Ubuntu 24.04 server at a provider such as DigitalOcean or Hetzner.
3. **Put the code on the server.** Ask Claude for the current copy-paste steps for your server; they use a
   read-only deploy key so the server can download this private repo.
4. **Install.** On the server: `bash /opt/regime-bot/deploy/setup.sh`. It asks for the Telegram token and
   chat id there, on the server, and stores them in `/etc/regimebot.env` (never in this repo, never in chat).

After that it runs by itself and restarts after any crash or reboot:

| When (Whitehorse time) | What |
|---|---|
| 15:00 every day | Daily run: fills, stops, brake checks, new orders for tomorrow's open. A Telegram alert for every trade and brake. |
| 02:00 | Night shift: misread regimes, stops too tight, rule breaks, and up to 3 ideas with before/after backtests. |
| 08:00 | Morning report: regime now and why, yesterday's trades and P&L, distance to the 15% brake, ideas waiting. |

Reply to the bot on Telegram: `status`, `apply 1` (or 2, 3), `skip`. Only your chat id is obeyed.
`apply` changes exactly one setting, re-runs the exam and logs it in CHANGELOG.md. If the exam then fails,
the bot stops trading.

Commands on the server: `regimebot status`, `regimebot restart`, `regimebot exam`.

## Real money

Not built. It would need at least 30 days of paper trading, the final checklist answered, and you typing
"go live". Even then, passing a backtest is not a promise of profit.
