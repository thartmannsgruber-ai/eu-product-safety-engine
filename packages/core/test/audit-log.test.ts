import { describe, it, expect } from 'vitest';
import { SqliteAlertStorage } from '../src/storage.js';
import type { AuditLogEntry } from '../src/storage.js';

describe('SqliteAlertStorage.writeAuditLog', () => {
  it('writes and persists an audit log entry in SQLite', () => {
    const storage = new SqliteAlertStorage(':memory:');

    const entry: AuditLogEntry = {
      lead_email: 'info@example.com',
      company: 'Example GmbH',
      country: 'Germany',
      skus_checked: 50,
      hits: 3,
      data_date: '13.11.2026',
      data_source: 'fixtures/safety_gate_2026_45.xml',
      engine_version: '1.0.0-test',
      timestamp: '2026-12-16T10:00:00Z',
      result_summary: JSON.stringify({ total_checked: 50, total_hits: 3 }),
    };

    // writeAuditLog should not throw
    expect(() => storage.writeAuditLog(entry)).not.toThrow();

    // Read back directly from the SQLite database
    const db = storage.getRawDatabase();
    const rows = db
      .prepare('SELECT * FROM audit_log WHERE lead_email = ?')
      .all(entry.lead_email as string) as Array<Record<string, unknown>>;

    expect(rows.length).toBe(1);
    const row = rows[0];
    expect(row.company).toBe('Example GmbH');
    expect(row.country).toBe('Germany');
    expect(row.skus_checked).toBe(50);
    expect(row.hits).toBe(3);
    expect(row.data_date).toBe('13.11.2026');
    expect(row.data_source).toBe('fixtures/safety_gate_2026_45.xml');
    expect(row.engine_version).toBe('1.0.0-test');
    expect(row.timestamp).toBe('2026-12-16T10:00:00Z');
    expect(row.result_summary).toBe(
      JSON.stringify({ total_checked: 50, total_hits: 3 }),
    );

    storage.close();
  });

  it('creates audit_log table automatically on init', () => {
    const storage = new SqliteAlertStorage(':memory:');
    const db = storage.getRawDatabase();

    const tables = db
      .prepare(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='audit_log'",
      )
      .all() as Array<{ name: string }>;

    expect(tables.length).toBe(1);
    expect(tables[0].name).toBe('audit_log');

    storage.close();
  });

  it('creates indexes on audit_log', () => {
    const storage = new SqliteAlertStorage(':memory:');
    const db = storage.getRawDatabase();

    const indexes = db
      .prepare(
        "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='audit_log'",
      )
      .all() as Array<{ name: string }>;

    const indexNames = indexes.map((i) => i.name);
    expect(indexNames).toContain('idx_audit_lead_email');
    expect(indexNames).toContain('idx_audit_timestamp');

    storage.close();
  });
});
