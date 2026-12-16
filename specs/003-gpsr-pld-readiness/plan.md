# Technical Plan — GPSR + PLD Readiness (P1 Features)

**Basierend auf:** `specs/003-gpsr-pld-readiness/spec.md`  
**Scope:** P1-Features nur (EAN-freies Matching, Ampel-System, Audit-Trail, PLD-Disclaimer)  
**Status:** Entwurf → Umsetzung nach Analyze-Gate

---

## 1. Zielzustand (Definition of Done)

| # | Anforderung | Akzeptanzkriterium |
|---|---|---|
| D1 | EAN-freies Name/Brand/Modell-Matching als Fallback bei keinem EAN-Treffer | `findMatchesForProduct` wird im Actor aufgerufen, wenn `check_gtin` 0 Treffer liefert; Ergebnis als 🟡 Gelb / 🔴 Rot im Ausgang sichtbar |
| D2 | Ampel-System ROT/GELB/GRÜN im Actor-Ausgang und MCP-Tool-Antwort | Jeder zurückgegebene Alert trägt `classification` (`Rot`\|`Gelb`\|`Gruen`) und `severity` (`RED`\|`YELLOW`\|`GREEN`) |
| D3 | Audit-Trail: `audit_log`-Tabelle in SQLite mit Datenstand, Zeitstempel, Engine-Version | Jeder Actor-Run schreibt einen `audit_log`-Eintrag (lead_email, skus_checked, hits, data_date, data_source, timestamp, result_summary) |
| D4 | PLD-Disclaimer in allen Actor- und MCP-Outputs (wenn `include_disclaimer: true`, default) | Disclaimer-Text erscheint im Actor-Run-Ergebnis und in allen 5 MCP-Tool-Antworten |
| D5 | Keine Regressionen: 522 bestehende Tests grün, `tsc --noEmit` fehlerfrei | `npm test` und `npm run typecheck` bestehen |

---

## 2. Architektur-Änderungen (Delta)

### 2.1 `packages/core/src/storage.ts` — `SqliteAlertStorage`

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
    result_summary TEXT
);
CREATE INDEX IF NOT EXISTS idx_audit_lead_email ON audit_log(lead_email);
CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_log(timestamp);
```

Neue Methode `writeAuditLog(entry: AuditLogEntry): Promise<void>` auf `IAlertStorage` und beider Implementierungen (`MemoryAlertStorage` als No-op / Stub, `SqliteAlertStorage` als echter Schreibvorgang).

### 2.2 `packages/core/src/index.ts`

Export von `AuditLogEntry`-Typ und `writeAuditLog` (über Storage-Interface).

### 2.3 `packages/core/src/matcher.ts` — bereits vorhanden

Keine Änderung nötig. `matchProductToAlert`, `findMatchesForProduct`, `classifyScore` liegen vor. Wird im Actor neu aufgerufen als EAN-freier Fallback.

### 2.4 `apps/actor/src/actor.ts` — `runActor`

- Nach EAN-Prüfung (Schritt 1) und vor ASIN/Query-Schritt: Wenn `eansToProcess` leer oder alle EANs ohne Treffer, und `input.query` oder `input.category` gesetzt → `findMatchesForProduct` über `storage.findAlerts` + Matcher als Fallback aufrufen.
- Jedes matched Alert erhält `classification` + `severity` aus dem Matcher.
- `RUN_SUMMARY` um `audit_snapshot` erweitern (data_date, data_source, timestamp, engine_version).
- `include_disclaimer` Input-Parameter (default `true`); Disclaimer-Text ins Ergebnis aufnehmen.
- Am Ende des Runs: `writeAuditLog` aufrufen mit Zusammenfassung.

### 2.5 `apps/mcp/src/tools.ts` — 5 MCP-Tools

- `check_ean_safety`: Antwort enthält `classification`/`severity` + Disclaimer.
- `search_product_recalls`: Antwort enthält Ampel-Status pro Treffer + Disclaimer.
- Alle 5 Tools: `include_disclaimer`-Flag (default `true`) im Output.

### 2.6 `apps/actor/src/ppe.ts` — optional

Keine Änderung für P1 (kein neuer PPE-Event nötig; `certificate_generated` ist P2).

---

## 3. Risiken & Mitigation

| Risiko | Wirkung | Mitigation |
|---|---|---|
| Fuzzy-Matching liefert False Positives (Gelb/Rot bei unpassendem Produkt) | B2B-Kunden erhalten unnötige Warnungen | Schwellenwerte konservativ (Red ≥ 0.85, Yellow ≥ 0.65); "Gelb" = manuelle Prüfung empfohlen, keine automatische Sperre |
| SQLite `audit_log` Migration bei bestehenden Installationen | Datenverlust oder Schema-Konflikt | `CREATE TABLE IF NOT EXISTS` — non-destruktiv, keine bestehenden Tabellen verändert |
| Performance: Fuzzy-Matching über alle Alerts bei großem Bestand | Laufzeit steigt linear mit Alert-Anzahl | Limit auf `maxItems` (default 20, max 50); Matcher nur als Fallback nach EAN-Prüfung |

---

## 4. Abhängigkeiten

- Keine neuen npm-Pakete erforderlich (Matcher existiert, `node:sqlite` bereits vorhanden).
- `vitest` Tests für neuen Code unter `packages/core/test/` und `apps/actor/test/`.

---

## 5. Analyze-Gate (vor Code-Start)

Bevor die erste Codezeile geschrieben wird:
- [ ] Spec gelesen und verstanden (P1-Scope klar)
- [ ] Bestehender Matcher-Code in `matcher.ts` geprüft (vollständig, keine Änderung nötig)
- [ ] Storage-Interface `IAlertStorage` geprüft (neue Methode `writeAuditLog` hinzufügen)
- [ ] Actor-Input-Schema geprüft (`include_disclaimer` hinzufügen)

Nach dem Analyze-Gate: Umsetzung gemäß `tasks.md`.
