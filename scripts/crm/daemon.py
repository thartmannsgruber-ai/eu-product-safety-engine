"""
scripts/crm/daemon.py
24/7 Autonomer Hintergrund-Daemon fuer ProductSafetyEngine CRM:
- Scannt das Postfach kontinuierlich nach Lead-Antworten.
- Erkennung von Absagen -> Sofortige Blacklist (Goldene Regel) + Telegram-Ping.
- Erkennung von Testanfragen mit EANs -> Engine-Anstoss + Report + Telegram-HITL-Push.
- Verarbeitet Telegram-Klicks (Freigeben / Ablehnen) in Echtzeit.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Sicherstellen, dass das Projektverzeichnis im sys.path liegt
project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from scripts.crm.crawler import InboundMailCrawler
from scripts.crm.telegram_bot import get_default_bot

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("CRM.Daemon")


def run_daemon(poll_interval: int = 15, mail_check_interval: int = 120, max_runs: int = 0) -> None:
    """
    Hauptschleife des Daemons:
    - poll_interval: Sekunden zwischen Telegram-Polls (fuer verzweiflungsfreie Echtzeit-Reaktion)
    - mail_check_interval: Sekunden zwischen Postfach-Scans
    - max_runs: 0 fuer Endlosschleife, > 0 fuer kontrollierte Test-Laeufe
    """
    bot = get_default_bot()
    crawler = InboundMailCrawler(auto_draft=True)

    logger.info("=========================================================")
    logger.info("  PRODUCT SAFETY ENGINE CRM - 24/7 DAEMON GESTARTET")
    logger.info(f"  Bot: @{bot.get_me().get('result', {}).get('username', 'unbekannt')}")
    logger.info(f"  Telegram Poll: alle {poll_interval}s | Mail Scan: alle {mail_check_interval}s")
    logger.info("=========================================================")

    offset_file = project_root / ".crm" / "telegram_state.json"
    telegram_offset = 0
    if offset_file.exists():
        try:
            with open(offset_file, "r", encoding="utf-8") as f:
                telegram_offset = json.load(f).get("offset", 0)
                logger.info(f"[DAEMON] Telegram-Offset geladen: {telegram_offset}")
        except (json.JSONDecodeError, OSError) as load_err:
            logger.warning(f"[DAEMON] Fehler beim Laden des Telegram-Offsets ({load_err}). Starte bei 0.")
            telegram_offset = 0

    last_mail_check = 0.0
    runs = 0

    while True:
        iter_start = time.monotonic()
        try:
            # 1. Telegram Updates verarbeiten (Button-Klicks & Chat-ID Erfassung)
            updates = bot.get_updates(offset=telegram_offset, timeout=poll_interval)
            if updates:
                for u in updates:
                    telegram_offset = max(telegram_offset, u.get("update_id", 0) + 1)
                    bot.handle_update(u)
                # Offset atomar sichern
                try:
                    offset_file.parent.mkdir(parents=True, exist_ok=True)
                    temp_f = offset_file.with_suffix(".tmp")
                    with open(temp_f, "w", encoding="utf-8") as f:
                        json.dump({"offset": telegram_offset, "updated_at": datetime.now(timezone.utc).isoformat()}, f)
                        f.flush()
                        os.fsync(f.fileno())
                    temp_f.replace(offset_file)
                    logger.debug(f"[DAEMON] Telegram-Offset gesichert: {telegram_offset}")
                except Exception as save_err:
                    logger.warning(f"[DAEMON] Fehler beim Sichern des Telegram-Offsets: {save_err}")

            # 2. Regelmaessiger Postfach-Scan
            now = time.time()
            if now - last_mail_check >= mail_check_interval:
                last_mail_check = now
                try:
                    logger.info("[DAEMON] Fuehre Postfach-Scan aus...")
                    # Fuehrt Crawl aus (automatisch Microsoft Graph fuer info@thfc-consulting.de oder IMAP-Fallback)
                    results = crawler.crawl()
                    if results:
                        logger.info(f"[DAEMON] {len(results)} Inbound-Nachrichten gescannt/verarbeitet.")
                except ValueError as ve:
                    # Fehlende Credentials werden protokolliert, blockieren den Daemon aber nicht
                    logger.debug(f"[DAEMON] Scan uebersprungen: {ve}")
                except Exception as mail_exc:
                    logger.warning(f"[DAEMON] Fehler beim Postfach-Scan: {mail_exc}")

            runs += 1
            if max_runs > 0 and runs >= max_runs:
                logger.info(f"[DAEMON] max_runs={max_runs} erreicht. Beende Schleife.")
                break

            if not updates and (time.monotonic() - iter_start) < 1.0:
                time.sleep(min(float(poll_interval), 5.0))

        except KeyboardInterrupt:
            logger.info("[DAEMON] Beende Daemon auf Nutzeranforderung.")
            break
        except Exception as loop_exc:
            logger.error(f"[DAEMON] Unerwarteter Fehler im Loop: {loop_exc}")
            time.sleep(5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="24/7 CRM Daemon")
    parser.add_argument("--poll-interval", type=int, default=10, help="Telegram-Poll Intervall in Sekunden")
    parser.add_argument("--mail-interval", type=int, default=120, help="E-Mail-Scan Intervall in Sekunden")
    parser.add_argument("--once", action="store_true", help="Einmaliger Durchlauf (kein Loop)")
    args = parser.parse_args()

    max_r = 1 if args.once else 0
    run_daemon(poll_interval=args.poll_interval, mail_check_interval=args.mail_interval, max_runs=max_r)
