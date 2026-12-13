import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { topCompetencies, chemistryPanel } from '../dist/robust.mjs';

const pool = { config: { competencies: { hava: { label: 'Hava hakimiyeti' }, ilerletme: { label: 'İlerletme' }, orta: { label: 'Orta' }, dripling: { label: 'Dripling' } } } };

test('top competencies are the three highest, labelled and escaped', () => {
  const html = topCompetencies({ competencies: { hava: 97.2, ilerletme: 84, orta: 51, dripling: null, '<x>': 99 } }, pool);
  assert.ok(html.indexOf('&lt;x&gt;') < html.indexOf('Hava hakimiyeti'));
  assert.ok(html.includes('Hava hakimiyeti <b>97</b>'));
  assert.ok(!html.includes('Orta'));
  assert.equal(topCompetencies({ competencies: {} }, pool), '—');
});

test('chemistry panel lists bonded pairs and explains an empty squad', () => {
  const empty = chemistryPanel({ chemistry_pairs: [] });
  assert.match(empty, /bağlı oyuncu çifti yok|çifti yok/);
  const html = chemistryPanel({ chemistry_pairs: [{ a: 'A <b>', b: 'B', reasons: ['aynı kulüp'], neighbours: true }] });
  assert.ok(html.includes('A &lt;b&gt;'));
  assert.ok(html.includes('komşu mevki'));
});

test('shipped current pool carries playing styles and competencies', async () => {
  const pool = JSON.parse(await readFile(new URL('../dist/data/squad_pool_current.json', import.meta.url), 'utf8'));
  assert.ok(Object.keys(pool.config.styles).length >= 6);
  const c = pool.candidates.find(item => item.subrole !== 'GK');
  assert.ok(c.style_scores.sahiplik >= 0 && c.style_scores.sahiplik <= 100);
  assert.ok('nation' in c && Array.isArray(c.previous_clubs));
});

test('lineup editor slot rules mirror the Python solver and every formation has 11 slots', async () => {
  const { SLOT_ROLES, FORMATIONS, slotInstances, eligible } = await import('../dist/robust.mjs');
  const python = await readFile(new URL('../../../../src/football_dss/squad_robust.py', import.meta.url), 'utf8');
  for (const [slot, roles] of Object.entries(SLOT_ROLES)) {
    const match = python.match(new RegExp(`"${slot}": \(([^)]*)\)`));
    assert.ok(match, slot);
    const pyRoles = [...match[1].matchAll(/"(\w+)"/g)].map(m => m[1]);
    assert.deepEqual(roles, pyRoles, slot);
  }
  for (const formation of Object.keys(FORMATIONS)) assert.equal(slotInstances(formation).flat().length, 11, formation);
  assert.equal(eligible({ subrole: 'W', side: 'R' }, 'LW'), false);
  assert.equal(eligible({ subrole: 'W', side: null }, 'LW'), true);
  assert.equal(eligible({ subrole: 'GK' }, 'ST'), false);
});
