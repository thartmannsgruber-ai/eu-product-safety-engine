# Tasks — GPSR + PLD Readiness (P1)

**Basierend auf:** `plan.md`  
**Status:** Geplant → Umsetzung

---

## T1 — `audit_log`-Tabelle + `writeAuditLog` im Storage (packages/core)

- [ ] T1.1: `AuditLogEntry`-Interface in `packages/core/src/storage.ts` definieren (Felder: lead_email, company, country, skus_checked, hits, data_date, data_source, engine_version, timestamp, result_summary)
- [ ] T1.2: `writeAuditLog(entry: AuditLogEntry): Promise<void>` zum `IAlertStorage`-Interface hinzufügen
- [ ] T1.3: `writeAuditLog` in `MemoryAlertStorage` als No-op-Stub implementieren (Resolver-kompatibel)
- [ ] T1.4: `CREATE TABLE IF NOT EXISTS audit_log` + Indizes in `SqliteAlertStorage.initTables()` hinzufügen
- [ ] T1.5: `writeAuditLog` in `SqliteAlertStorage` implementieren (INSERT in audit_log)
- [ ] T1.6: Export von `AuditLogEntry` und `writeAuditLog` über `packages/core/src/index.ts`
- [ ] T1.7: Test `packages/core/test/audit-log.test.ts` erstellen (Insert + Abfrage von audit_log-Einträgen)
- [ ] T1.8: `npm test -w packages/core` und `npm run typecheck` fehlerfrei

## T2 — EAN-freies Name/Brand/Modell-Matching im Actor (apps/actor)

- [ ] T2.1: `include_disclaimer` Input-Parameter zum `ActorInputObjectSchema` hinzufügen (boolean, default true)
- [ ] T2.2: `PLD_DISCLAIMER_DE` / `PLD_DISCLAIMER_EN` Konstante in `apps/actor/src/actor.ts` definieren
- [ ] T2.3: Nach EAN-Prüfung (Schritt 1 in `runActor`): Fallback auf `findMatchesForProduct` aus `@productsafetyengine/core/matcher`, wenn EAN-Ergebnisse leer sind und `input.query`/`input.category` gesetzt
- [ ] T2.4: Jedes matched Alert erhält `classification` (`Rot`\|`Gelb`\|`Gruen`) und `severity` (`RED`\|`YELLOW`\|`GREEN`) aus dem Matcher
- [ ] T2.5: `RUN_SUMMARY` um `audit_snapshot` erweitern (data_date, data_source, timestamp, engine_version)
- [ ] T2.6: Am Ende des Runs: `writeAuditLog` aufrufen mit Laufungs-Zusammenfassung
- [ ] T2.7: Test `apps/actor/test/matcher-fallback.test.ts` erstellen (EAN-freier Treffer über Produktname)
- [ ] T2.8: `npm test -w apps/actor` und `npm run typecheck` fehlerfrei

## T3 — Ampel-System + Disclaimer in MCP-Tools (apps/mcp)

- [ ] T3.1: `check_ean_safety`-Tool: Antwort enthält `classification`/`severity` pro Treffer + `disclaimer` (wenn `include_disclaimer`)
- [ ] T3.2: `search_product_recalls`-Tool: Antwort enthält Ampel-Status pro Treffer + `disclaimer`
- [ ] T3.3: Alle 5 MCP-Tools: `include_disclaimer`-Flag im Output (default true)
- [ ] T3.4: Test `apps/mcp/test/matcher-fallback.test.ts` erstellen (MCP-Antwort mit classification + disclaimer)
- [ ] T3.5: `npm test -w apps/mcp` und `npm run typecheck` fehlerfrei

## T4 — Integrationstest & End-to-End (root)

- [ ] T4.1: E2E-Test: Actor-Run mit EAN-freiem Produktnamen → 🟡 Gelb / 🔴 Rot zurück
- [ ] T4.2: E2E-Test: Actor-Run schreibt `audit_log`-Eintrag (SQLite persistent)
- [ ] T4.3: E2E-Test: Disclaimer-Text im Actor-Output vorhanden
- [ ] T4.4: `npm test` (alle 27 Test-Dateien) grün
- [ ] T4.5: `npm run typecheck` grün

## T5 — Commit & Push

- [ ] T5.1: Alle geänderten Dateien stagen
- [ ] T5.2: Conventional Commit (`feat(core): ...`) erstellen
- [ ] T5.3: Auf `origin/main` pushen

---

## Analyze-Gate-Checkliste (vor T1-Start)

- [x] Spec `specs/003-gpsr-pld-readiness/spec.md` gelesen
- [x] `matcher.ts` geprüft: `findMatchesForProduct`, `classifyScore`, `MatchResult` existieren vollständig
- [x] `storage.ts` geprüft: `IAlertStorage`-Interface, `SqliteAlertStorage`, `MemoryAlertStorage` verstanden
- [x] `actor.ts` geprüft: `runActor`-Flow, PPE-Events, `RUN_SUMMARY` verstanden
- [x] Plan `plan.md` erstellt
