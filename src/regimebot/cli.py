"""Commands you copy-paste on the server:

  regimebot exam        run the walk-forward exam (takes a few minutes)
  regimebot run         the daily paper-trading run (the timer does this at 15:00)
  regimebot nightly     the night-shift review (the timer does this at 02:00)
  regimebot report      the morning report (the timer does this at 08:00)
  regimebot listen      listens for your Telegram replies (runs all the time as a service)
  regimebot status      account, positions and brake distance
  regimebot restart     switch the bot back on after the 15% emergency brake (only by hand)
"""

from __future__ import annotations

import logging
import re
import sys
import time

from . import exam, live, nightly, report, telegram


def listen() -> None:
    offset = None
    telegram.send("Regime bot listener started. Reply \"status\", \"apply 1\" or \"skip\".")
    while True:
        try:
            for u in telegram.poll(offset):
                offset = u["update_id"] + 1
                if not u["from_me"]:
                    continue  # ignore anyone who is not you
                text = u["text"].lower()
                m = re.fullmatch(r"apply\s+([123])", text)
                if m:
                    telegram.send("Applying and re-running the exam. This takes a few minutes...")
                    telegram.send(nightly.apply(int(m.group(1))))
                elif text == "skip":
                    telegram.send(nightly.skip())
                elif text == "status":
                    telegram.send(live.status())
                else:
                    telegram.send("I understand: \"status\", \"apply 1\", \"apply 2\", \"apply 3\", \"skip\". "
                                  "Restarting after the emergency brake is only possible on the server.")
        except Exception as e:  # keep listening; systemd restarts us if we die anyway
            logging.error("listener error: %s", type(e).__name__)
            time.sleep(30)


def main(argv=None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = list(sys.argv[1:] if argv is None else argv)
    cmd = args[0] if args else "help"
    if cmd == "exam":
        exam.main(args[1:])
    elif cmd == "run":
        live.run_daily()
    elif cmd == "nightly":
        nightly.run_nightly()
    elif cmd == "report":
        report.send()
    elif cmd == "listen":
        listen()
    elif cmd == "status":
        print(live.status())
    elif cmd == "restart":
        live.restart()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
