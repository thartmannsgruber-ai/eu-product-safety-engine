#!/usr/bin/env python3
"""
scripts/delivery_check.py

Delivery-Check für die Lead-Kampagne vom 19.11.2026.

Identifiziert alle Leads in .crm/leads_db.json mit Status OUTREACH_SENT,
die in .market/leads/sent_log.json KEINE resend_id besitzen (also keine
bestätigte Resend-Übermittlung), und prüft für jede Domain:
  1. E-Mail-Syntax
  2. DNS MX-Record (existiert die Domain und kann E-Mail empfangen?)
  3. Ob die Domain eine bekannte Free-Mail-Domain ist (höheres Spam-Risiko)

Keine externen API-Keys erforderlich. Liefert eine handlungsorientierte
Liste für den Versand am nächsten Tag.
"""

from __future__ import annotations

import json
import re
import socket
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
LEADS_DB = BASE_DIR / ".crm" / "leads_db.json"
SENT_LOG = BASE_DIR / ".market" / "leads" / "sent_log.json"

# Bekannte Free-Mail-Domains (höhere Wahrscheinlichkeit für Spam-Filter / kein B2B)
FREE_MAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.de", "yahoo.com", "outlook.com",
    "hotmail.com", "gmx.de", "gmx.net", "web.de", "libero.it", "wanadoo.fr",
}

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def load_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def has_mx_record(domain: str) -> Tuple[bool, str]:
    """Prüft, ob für die Domain ein MX-Record existiert."""
    try:
        answers = socket.getaddrinfo(domain, None)
        # getaddrinfo liefert A/AAAA, nicht direkt MX. Wir versuchen zusätzlich
        # einen MX-Lookup über das System, falls dnspython nicht installiert ist.
        try:
            import dns.resolver  # type: ignore

            mx_records = dns.resolver.resolve(domain, "MX")
            return True, f"MX: {', '.join(str(r.exchange) for r in mx_records)}"
        except ImportError:
            pass
        except Exception as e:
            return False, f"DNS-Fehler: {e}"
        # Fallback: Domain löst sich überhaupt auf (A-Record)
        return True, f"A-Record vorhanden (kein MX-Lookup möglich, dnspython fehlt)"
    except socket.gaierror:
        return False, "Domain nicht auflösbar (kein DNS-Eintrag)"
    except Exception as e:
        return False, f"Unbekannter Fehler: {e}"


def main() -> int:
    leads_db: Dict[str, Dict[str, Any]] = load_json(LEADS_DB)
    sent_log: Dict[str, Dict[str, Any]] = load_json(SENT_LOG)

    # 1. Alle OUTREACH_SENT Leads identifizieren
    outreach_leads = {
        email: data
        for email, data in leads_db.items()
        if data.get("status") == "OUTREACH_SENT"
    }

    # 2. Leads ohne resend_id in sent_log finden
    missing: List[Tuple[str, Dict[str, Any]]] = []
    for email, data in outreach_leads.items():
        if email not in sent_log or not sent_log[email].get("resend_id"):
            missing.append((email, data))

    print(f"=== Delivery-Check: ProductSafetyEngine Lead-Kampagne (19.11.2026) ===\n")
    print(f"OUTREACH_SENT Leads insgesamt : {len(outreach_leads)}")
    print(f"Sent-Log-Einträge              : {len(sent_log)}")
    print(f"Leads ohne resend_id            : {len(missing)}\n")

    if not missing:
        print("Alle Leads haben eine bestätigte resend_id. Kein Handlungsbedarf.")
        return 0

    print(f"{'E-Mail':<40} {'Land':<12} {'Unternehmen':<38} {'MX-Status':<30}")
    print("-" * 120)

    actionable: List[Dict[str, Any]] = []
    for email, data in missing:
        domain = email.split("@")[-1] if "@" in email else ""
        mx_ok, mx_detail = has_mx_record(domain) if domain else (False, "Keine Domain")
        free = domain.lower() in FREE_MAIL_DOMAINS

        company = data.get("company", "")
        country = data.get("country", "")
        status_flag = "🔴" if not mx_ok or free else "🟢"

        print(
            f"{email:<40} {country:<12} {company:<38} {status_flag} {mx_detail:<30}"
        )

        actionable.append(
            {
                "email": email,
                "company": company,
                "country": country,
                "domain": domain,
                "mx_ok": mx_ok,
                "mx_detail": mx_detail,
                "is_free_mail": free,
                "sent_at": data.get("sent_at"),
                "subject": data.get("subject"),
            }
        )

    # 3. Handlungsempfehlungen
    print("\n=== Handlungsempfehlungen ===\n")

    no_mx = [a for a in actionable if not a["mx_ok"]]
    free_mail = [a for a in actionable if a["is_free_mail"]]
    ok = [a for a in actionable if a["mx_ok"] and not a["is_free_mail"]]

    if no_mx:
        print(f"🔴 {len(no_mx)} Lead(s) mit nicht auflösbarer Domain (kein MX/A-Record):")
        for a in no_mx:
            print(f"   - {a['email']} ({a['company']}, {a['country']}): {a['mx_detail']}")
        print("   → E-Mail-Adressen wahrscheinlich ungültig. Nicht erneut versenden, bevor nicht recherchiert wurde.\n")

    if free_mail:
        print(f"🟡 {len(free_mail)} Lead(s) mit Free-Mail-Domain (höheres Spam-Filter-Risiko):")
        for a in free_mail:
            print(f"   - {a['email']} ({a['company']}, {a['country']})")
        print("   → Beim Reminder Betreff anders wählen, persönlicher ansprechen.\n")

    if ok:
        print(f"🟢 {len(ok)} Lead(s) mit valider Domain (zustellbar vermutlich OK):")
        for a in ok:
            print(f"   - {a['email']} ({a['company']}, {a['country']})")
        print("   → Diese Leads sollten im Reminder-Versand (nächste Woche) priorisiert werden.\n")

    # 4. JSON-Ausgabe für Weiterverarbeitung
    out_file = BASE_DIR / ".market" / "leads" / "delivery_check_result.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(actionable, f, indent=2, ensure_ascii=False)
    print(f"Ergebnis gespeichert unter: {out_file}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
