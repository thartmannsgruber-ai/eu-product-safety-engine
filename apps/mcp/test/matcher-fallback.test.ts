import { describe, it, expect } from 'vitest';
import { executeCheckEanSafety, executeSearchProductRecalls } from '../src/tools.js';
import { SqliteAlertStorage } from '@productsafetyengine/core';

describe('MCP: GPSR Ampel-Status + PLD-Disclaimer', () => {
  const storage = new SqliteAlertStorage(':memory:');

  it('check_ean_safety liefert classification=Rot + PLD-Disclaimer bei Treffer', async () => {
    await storage.insertAlerts([
      {
        alert_number: 'A1/0001/26',
        case_number: '26/00001',
        publication_date: '13/11/2026',
        category: 'Toys',
        product: 'Teddy Bear',
        brand: 'TeddyCo',
        model: 'TB-100',
        ean_barcodes: ['4006381333931'],
        risk_type: 'Choking',
        danger_description: 'Small parts',
        measures: 'Recall',
        notifying_country: 'Germany',
        country_of_origin: 'China',
        risk_level: 'Serious',
        source_url: '',
      },
    ]);

    const result = await executeCheckEanSafety(
      { ean: '4006381333931', include_disclaimer: true },
      storage,
    );

    const content = JSON.parse((result.content[0] as { text: string }).text);
    expect(content.found).toBe(true);
    expect(content.alerts[0].classification).toBe('Rot');
    expect(content.alerts[0].severity).toBe('RED');
    expect(content.disclaimer).toContain('Produkthaftung');
    expect(content.disclaimer).toContain('EU 2024/2853');
  });

  it('search_product_recalls liefert Ampel-Status und Disclaimer', async () => {
    const result = await executeSearchProductRecalls(
      { query: 'Teddybär', category: 'Toys', include_disclaimer: true },
      storage,
    );

    const content = JSON.parse((result.content[0] as { text: string }).text);
    expect(content.disclaimer).toContain('Produkthaftung');
    expect(content.disclaimer).toContain('EU 2024/2853');
    // Jeder Alert sollte classification/severity haben
    for (const alert of content.alerts) {
      expect(['Rot', 'Gelb', 'Gruen']).toContain(alert.classification);
      expect(['RED', 'YELLOW', 'GREEN']).toContain(alert.severity);
    }
  });

  it('schaltet Disclaimer ab wenn include_disclaimer=false', async () => {
    const result = await executeCheckEanSafety(
      { ean: '4006381333931', include_disclaimer: false },
      storage,
    );

    const content = JSON.parse((result.content[0] as { text: string }).text);
    expect(content.disclaimer).toBeUndefined();
  });
});
