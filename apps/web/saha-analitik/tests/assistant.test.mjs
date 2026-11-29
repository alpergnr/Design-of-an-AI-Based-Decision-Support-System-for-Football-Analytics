import test from 'node:test';
import assert from 'node:assert/strict';
import { renderMarkdown, verificationText, argumentsText, EXAMPLES } from '../dist/assistant.mjs';

test('assistant markdown escapes HTML before formatting', () => {
  const html = renderMarkdown('**Arda** <img src=x onerror=alert(1)>\n- birinci\n- ikinci\n1. sıra');
  assert.ok(html.includes('<strong>Arda</strong>'));
  assert.ok(html.includes('&lt;img'));
  assert.ok(!html.includes('<img'));
  assert.ok(html.includes('<ul><li>birinci</li><li>ikinci</li></ul>'));
  assert.ok(html.includes('<ol><li>sıra</li></ol>'));
});

test('verification summary distinguishes verified, unverified and empty answers', () => {
  assert.equal(verificationText({ checked: 0, verified: 0, unverified: [] }).level, 'neutral');
  assert.equal(verificationText({ checked: 3, verified: 3, unverified: [] }).level, 'ok');
  const warn = verificationText({ checked: 3, verified: 2, unverified: ['75 milyon'] });
  assert.equal(warn.level, 'warn');
  assert.match(warn.text, /75 milyon/);
});

test('tool arguments are rendered compactly and examples exist', () => {
  assert.equal(argumentsText({ names: ['Haaland', 'Mbappé'], season: '2025/2026' }), 'names: Haaland, Mbappé · season: 2025/2026');
  assert.equal(argumentsText({}), 'parametresiz');
  assert.ok(EXAMPLES.length >= 4);
});
