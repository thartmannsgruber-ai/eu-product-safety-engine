# Spec 003: GPSR + EU-Produkthaftungsrichtlinie (PLD) Readiness

**Ziel:** ProductSafetyEngine bis 09.12.2026 (Inkrafttreten der EU Product Liability Directive (EU) 2024/2853) auf die neuen rechtlichen Anforderungen für Software als Produkt und GPSR-konforme Großhändler-Audits ausrichten.

**Status:** Entwurf (Implementierungsplan, keine Code-Änderungen noch)

---

## 1. Rechtlicher Hintergrund (Treiber)

| Treiber | Inkrafttreten | Bedeutung für die Engine |
|---|---|---|
| **GPSR (VO EU 2023/988)** | seit 13.12.2024 | Großhändler/Importeure haften direkt für Sicherheitsmängel, wenn Hersteller außerhalb der EU sitzen. Marktplatz-Sperren (Amazon/eBay/Bol.com) bei RAPEX-Meldungen. |
| **EU Product Liability Directive (EU) 2024/2853 (PLD)** | **09.12.2026** | Software/SaaS gilt als „Produkt“ unter strikter, verschuldensunabhängiger Produkthaftung. Kein vertraglicher Haftungsausschluss möglich. Haftung für Defekte durch fehlende Updates. |
| **Cyber Resilience Act** | Meldepflicht seit 11.09.2026 | Aktiv ausgenutzte Schwachstellen müssen gemeldet werden (betrifft Actor/Infrastruktur). |

---

## 2. GPSR-spezifische Feature-Erweiterungen

### 2.1 Name/Brand/Modell-Matching (EAN-freie Suche)

**Problem:** Ein großer Teil der RAPEX-Meldungen besitzt **keine hinterlegte EAN**. Der aktuelle `check_gtin()` liefert dann 0 Treffer, auch wenn das Produkt gefährlich ist.

**Lösung:** Zweiter Matching-Pfad über `product` + `brand` + `model` (Fuzzy/String-Matching), ausgelöst wenn keine EAN vorhanden oder kein EAN-Treffer erzielt wurde.

| Feld | Priorität | Umsetzung |
|---|---|---|
| `product` (Produktname) | Hoch | Exakter + enthalten-Vergleich (case-insensitive) |
| `brand` (Marke) | Hoch | Exakter + enthalten-Vergleich |
| `model` (Modell/Typ) | Mittel | Exakter + enthalten-Vergleich |
| Kombinierter Score | Hoch | Gewichtete Summe, Treffer bei Schwelle ≥ 0,7 |

**Akzeptanzkriterium:** Ein Produkt ohne EAN, aber mit passendem Namen + Marke + Modell, wird als Treffer angezeigt (Ampel Gelb/Rot mit Hinweis: „Matching über Produktname, keine EAN verfügbar“).

### 2.2 Ampel-System für Katalog-Audits (ROT / GELB / GRÜN)

Der aktuelle Binary-Treffer (gefunden / nicht gefunden) reicht für B2B-Großhändler nicht aus.

| Ampel | Bedeutung | Kundenkommunikation |
|---|---|---|
| 🔴 ROT | Direkter RAPEX-Treffer (EAN oder Name/Brand/Modell) | Produkt sofort vom Markt nehmen, Rückruf prüfen |
| 🟡 GELB | Treffer über Produktname ohne EAN (Unsicherheit) | Manuelle Prüfung empfohlen, Hersteller kontaktieren |
| 🟢 GRÜN | Kein Treffer im aktuellen Datenbestand | „Kein Treffer bedeutet nicht, dass das Produkt sicher ist“ (Disclaimer) |

### 2.3 Herkunftsland & Notifizierender Staat

Für Großhändler wichtig: Herkunftsland (China etc.) und welcher EU-Staat die Meldung veröffentlicht hat, für Regress- und Dokumentationszwecke. Bereits im `AuditHit` vorhanden, muss aber im Actor-Ausgang und MCP-Tool explizit ausgegeben werden.

### 2.4 Wöchentliche Überwachung (monitor_weekly_alerts)

Bereits als MCP-Tool vorhanden. Für den Actor: `weekly-monitored` PPE-Event als Abonnement-Modell (Großhändler lassen ihr Sortiment wöchentlich neu prüfen, wenn RAPEX-Updates erscheinen).

---

## 3. PLD-spezifische Feature-Erweiterungen (ab 09.12.2026)

### 3.1 Audit-Trail & Datenbank-Versionierung

**PLD-Anforderung:** Bei einem Haftungsfall muss nachweisbar sein, wann ein Produkt gegen welchen Datenstand geprüft wurde.

| Neues Feld | Bedeutung |
|---|---|
| `audit_data_date` | RAPEX-Datenstand zum Prüfzeitpunkt (z. B. „13.11.2026, Woche 45“) |
| `audit_data_source` | Quelle (Fixture / SQLite / Live-Sync) |
| `audit_timestamp` | UTC-Zeitstempel der Prüfung |
| `audit_engine_version` | Version des ProductSafetyEngine (Git-Commit / Release-Tag) |

**Umsetzung:** `AuditRunReport` erhält zusätzliches Feld `audit_snapshot` mit den oben genannten Werten. Jeder Actor-Run und jeder MCP-Call schreibt einen Audit-Eintrag (SQLite-Tabelle `audit_log`).

### 3.2 „Substantial Modification“-Tracking

PLD: Wenn ein Produkt wesentlich geändert wird, beginnt die Haftungsfrist neu. Für den Kunden relevant: Wenn ein Großhändler sein Sortiment aktualisiert, muss er die betroffenen SKUs neu prüfen.

**Feature:** `recheck_after_modification` Flag im Actor-Input. Wenn gesetzt, werden nur als „geändert“ markierte SKUs neu geprüft, mit neuem Audit-Timestamp.

### 3.3 Haftungsdisclaimer erweitern

Der aktuelle Disclaimer („Kein Treffer bedeutet nicht, dass das Produkt sicher ist“) muss um PLD-relevante Hinweise ergänzt werden:

- „Dieses Tool ist Software im Sinne der EU-Produkthaftungsrichtlinie (EU) 2024/2853.“
- „Keine Gewähr für Vollständigkeit der RAPEX-Datenbank.“
- „Ersetzt keine rechtliche Prüfung durch einen qualifizierten Berater.“

Wird automatisch an jeden Actor-Ausgang und jede MCP-Antwort angehängt (wenn `include_disclaimer: true`, default `true`).

### 3.4 PDF-Zertifikat für Marktplätze (Amazon GPSR Compliance Proof)

Großhändler benötigen ein PDF-Dokument, das sie Amazon/eBay/Bol.com als GPSR-Compliance-Nachweis vorlegen können.

**Ausgabe:** Ein PDF pro SKU oder pro Batch mit:
- EAN / Produktname / Marke
- Prüfdatum und RAPEX-Datenstand
- Ergebnis (ROT/GELB/GRÜN)
- RAPEX-Alert-Nummer (falls Treffer)
- Unterschrift/Stempel-Placeholder (THFC Consulting)

---

## 4. Technische Umsetzung (Pakete)

### 4.1 `packages/core`

- Neue Funktion `check_by_name_brand_model(product, brand, model)` → `List[AuditHit]` mit Konfidenz-Score
- Neue Storage-Tabelle `audit_log` (SQLite): `id, email_lead, skus_checked, data_date, data_source, timestamp, result_summary`
- Erweiterung `AuditRunReport` um `audit_snapshot`

### 4.2 `packages/fetcher`

- Keine Änderung nötig (bereits ETag/Rate-Limit/robots.txt)
- Optional: `syncSafetyGate` speichert den abgerufenen `report_date` / `report_week` für Versionsnachweis

### 4.3 `apps/actor`

- Neuer Input-Parameter: `include_disclaimer` (boolean, default true)
- Neuer Input-Parameter: `certificate_format` (`none` \| `pdf` \| `json`)
- Neuer PPE-Event: `certificate_generated` ($0,010 pro PDF)
- Actor-Ausgang enthält `audit_snapshot` und `disclaimer_text`
- Fuzzy-Matching als Fallback bei keinem EAN-Treffer

### 4.4 `apps/mcp`

- Neues Tool: `generate_safety_certificate` (PDF/JSON für Marktplatz-Nachweis)
- Erweiterung `check_ean_safety`: Rückgabe enthält `audit_snapshot` und erweiterten Disclaimer
- Erweiterung aller 5 Tools um PLD-Hinweis bei Software-Haftung

---

## 5. Datenbank-Migration (SQLite)

Neue Tabelle `audit_log`:

```sql
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_email TEXT,
    company TEXT,
    country TEXT,
    skus_checked INTEGER DEFAULT 0,
    hits INTEGER DEFAULT 0,
    data_date TEXT,
    data_source TEXT,
    engine_version TEXT,
    timestamp TEXT DEFAULT (datetime('now')),
    result_summary TEXT  -- JSON
);
CREATE INDEX IF NOT EXISTS idx_audit_lead_email ON audit_log(lead_email);
CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_log(timestamp);
```

Migration über `PRAGMA user_version` oder explizites `CREATE TABLE IF NOT EXISTS` beim ersten Start (keine destruktiven Änderungen).

---

## 6. Prioritäten & Timeline

| Phase | Feature | Priorität | Ziel | Aufwand |
|---|---|---|---|---|
| **P1 (sofort)** | Name/Brand/Modell-Matching (EAN-frei) | Hoch | Vor Reminder-Kampagne | 2–3 Tage |
| **P1** | Ampel-System ROT/GELB/GRÜN | Hoch | Vor Reminder-Kampagne | 1 Tag |
| **P1** | Audit-Trail (`audit_log` Tabelle) | Hoch | Bis 09.12.2026 | 1 Tag |
| **P2** | PLD-Disclaimer in allen Outputs | Mittel | Bis 09.12.2026 | 0,5 Tag |
| **P2** | PDF-Zertifikat für Marktplätze | Mittel | Q1 2027 | 3–4 Tage |
| **P3** | „Substantial Modification“-Tracking | Niedrig | Q2 2027 | 2 Tage |
| **P3** | Wöchentliche Überwachung als Abo | Niedrig | Q2 2027 | 2 Tage |

---

## 7. Akzeptanzkriterien (Definition of Done)

1. Ein Produkt ohne EAN, aber mit passendem Namen + Marke, wird als 🟡 GELB oder 🔴 ROT angezeigt (nicht als „kein Treffer“).
2. Jeder Actor-Run und jeder MCP-Call schreibt einen `audit_log`-Eintrag mit Datenstand und Zeitstempel.
3. Alle MCP-Tool-Antworten enthalten den erweiterten PLD-Disclaimer.
4. Alle 522 bestehenden Tests laufen weiterhin grün (keine Regressionen).
5. TypeScript strict (`tsc --noEmit`) fehlerfrei.
6. Manueller Test: Actor-Run mit `include_disclaimer: true` liefert Disclaimer-Text im Output.

---

## 8. Offene Fragen / Entscheidungen

- **PDF-Generierung:** Bibliothek `pdfkit` (npm) oder externer Dienst? Empfehlung: `pdfkit` für lokale, offline-fähige Erzeugung.
- **Fuzzy-Matching-Algorithmus:** Levenshtein / cosine similarity über `product`+`brand`? Empfehlung: einfache Token-Überladung + Levenshtein, Schwelle konfigurierbar.
- **Audit-Log-Aufbewahrung:** Unbegrenzt oder 10 Jahre (PLD-Haftungsfrist)? Empfehlung: 10 Jahre, konfigurierbar.
