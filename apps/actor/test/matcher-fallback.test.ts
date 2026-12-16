import { describe, it, expect, vi } from 'vitest';
import { runActor } from '../src/actor.js';
import type { AlertRecord } from '@productsafetyengine/core';
import type { IAlertStorage, AuditLogEntry } from '@productsafetyengine/core';

// --------------------------------------------------------------------------- #
// Mock-Storage: liefert ein paar Alerts (mit und ohne EAN) für den Fallback-Test
// --------------------------------------------------------------------------- #
class MockStorage implements IAlertStorage {
  private alerts: AlertRecord[] = [
    {
      alert_number: 'A1/0001/26',
      case_number: '26/00001',
      publication_date: '13/11/2026',
      category: 'Toys',
      product: 'Teddy Bear Plush',
      brand: 'TeddyCo',
      model: 'TB-100',
      ean_barcodes: [],
      risk_type: 'Choking',
      danger_description: 'Small detachable parts',
      measures: 'Recall',
      notifying_country: 'Germany',
      country_of_origin: 'China',
      risk_level: 'Serious',
      source_url: '',
    },
    {
      alert_number: 'A2/0002/26',
      case_number: '26/00002',
      publication_date: '13/11/2026',
      category: 'Toys',
      product: 'Plastic Building Blocks',
      brand: 'BuildCo',
      model: 'BB-200',
      ean_barcodes: ['4006381333931'],
      risk_type: 'Chemical',
      danger_description: 'Phthalates above limit',
      measures: 'Withdrawal',
      notifying_country: 'France',
      country_of_origin: 'China',
      risk_level: 'Serious',
      source_url: '',
    },
  ];

  async insertAlerts(): Promise<number> { return 0; }
  async getByEan(): Promise<AlertRecord[]> { return []; } // keine EAN-Treffer -> Fallback triggern
  async findAlerts(): Promise<AlertRecord[]> { return this.alerts; }
  async getWeeklyAlerts(): Promise<AlertRecord[]> { return []; }
  async getAlertByNumber(): Promise<AlertRecord | null> { return null; }
  async count(): Promise<number> { return this.alerts.length; }
  async clear(): Promise<void> { this.alerts = []; }
  close(): void {}
  async writeAuditLog(_entry: AuditLogEntry): Promise<void> {}
}

describe('Actor: EAN-freier Name/Brand/Modell-Matching Fallback (GPSR)', () => {
  it('matcht Produkte ohne EAN ueber Produktname + Marke und setzt Ampel-Status', async () => {
    const storage = new MockStorage();

    const result = await runActor(
      { query: 'Teddy Bear', maxItems: 10 },
      { storage, pushData: false },
    );

    expect(result.error).toBeUndefined();
    expect(result.totalCount).toBeGreaterThan(0);

    const hit = result.items[0];
    expect(hit.classification).toBeDefined();
    expect(['Rot', 'Gelb', 'Gruen']).toContain(hit.classification);
    expect(['RED', 'YELLOW', 'GREEN']).toContain(hit.severity);
    expect(hit.resolution_method).toBe('name_brand_model');
    expect(hit.input_kind).toBe('fuzzy');
  });

  it('liefert deutschen PLD-Disclaimer bei deutscher Query', async () => {
    const storage = new MockStorage();

    const result = await runActor(
      { query: 'Teddybär', maxItems: 10 },
      { storage, pushData: false },
    );

    expect(result.disclaimer).toBeDefined();
    expect(result.disclaimer).toContain('Produkthaftung');
    expect(result.disclaimer).toContain('EU 2024/2853');
  });

  it('liefert englischen PLD-Disclaimer bei englischer Query', async () => {
    const storage = new MockStorage();

    const result = await runActor(
      { query: 'Teddy Bear', maxItems: 10 },
      { storage, pushData: false },
    );

    expect(result.disclaimer).toBeDefined();
    expect(result.disclaimer).toContain('Product Liability Directive');
    expect(result.disclaimer).toContain('EU 2024/2853');
  });

  it('schreibt audit_log Eintrag via writeAuditLog', async () => {
    const storage = new MockStorage();
    const writeAuditLogSpy = vi.spyOn(storage, 'writeAuditLog');

    await runActor(
      { query: 'Teddy Bear', maxItems: 10 },
      { storage, pushData: false },
    );

    expect(writeAuditLogSpy).toHaveBeenCalledTimes(1);
    const entry = writeAuditLogSpy.mock.calls[0][0];
    expect(entry.skus_checked).toBeGreaterThan(0);
    expect(entry.engine_version).toBe('1.0.0-gpsr-pld');
    expect(entry.data_source).toBe('fixtures/safety_gate_2026_45.xml');
  });

  it('schaltet Disclaimer ab wenn include_disclaimer=false', async () => {
    const storage = new MockStorage();

    const result = await runActor(
      { query: 'Teddy Bear', maxItems: 10, include_disclaimer: false },
      { storage, pushData: false },
    );

    expect(result.disclaimer).toBeUndefined();
  });
});
