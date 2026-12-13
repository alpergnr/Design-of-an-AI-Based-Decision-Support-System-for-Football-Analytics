import { escapeHTML as e } from './core.mjs';

const API = 'http://127.0.0.1:4174/api';
const STORAGE_KEY = 'saha-assistant-v1';
const MAX_SENT = 8;
export const EXAMPLES = [
  'Premier League\'de 23 yaş altı, 20 milyon €\'dan ucuz en çok asist yapan bekler kim?',
  'Arda Güler\'in sezon sezon gelişimini özetle.',
  'Haaland ile Kylian Mbappé\'yi 2025/26 sezonunda karşılaştır.',
  'Bukayo Saka\'ya tarz olarak benzeyen daha ucuz kanatlar?',
  '120 milyon € bütçeyle 4-2-3-1 kadro kur.',
  'Değer modelinin hatası fiyatı sabit tutmaya göre ne kadar düşük?',
];
const TOOL_TR = {
  dataset_overview: 'Veri kapsamı', search_players: 'Oyuncu arama', get_player: 'Oyuncu profili', player_history: 'Sezon geçmişi',
  compare_players: 'Karşılaştırma', similar_players: 'Benzer oyuncular', build_squad: 'Kadro optimizasyonu', research_findings: 'Deney sonuçları',
};

// Minimal, escape-first Markdown: bold, inline code, bullet / numbered lists and paragraphs.
export function renderMarkdown(text) {
  const inline = value => e(value).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/`([^`]+)`/g, '<code>$1</code>');
  const blocks = [];
  let list = null;
  for (const raw of String(text || '').split('\n')) {
    const line = raw.trimEnd();
    const bullet = line.match(/^\s*(?:[-*•]|\d+[.)])\s+(.*)$/);
    if (bullet) {
      const ordered = /^\s*\d/.test(line);
      if (!list || list.ordered !== ordered) { list = { ordered, items: [] }; blocks.push(list); }
      list.items.push(inline(bullet[1]));
      continue;
    }
    list = null;
    if (!line.trim()) continue;
    const heading = line.match(/^#{1,4}\s+(.*)$/);
    blocks.push(heading ? `<p class="chat-heading">${inline(heading[1])}</p>` : `<p>${inline(line)}</p>`);
  }
  return blocks.map(block => typeof block === 'string' ? block : `<${block.ordered ? 'ol' : 'ul'}>${block.items.map(item => `<li>${item}</li>`).join('')}</${block.ordered ? 'ol' : 'ul'}>`).join('');
}

export function verificationText(verification) {
  const names = verification?.unverified_entities || [];
  const nameNote = names.length ? ` Veritabanında doğrulanamayan ad: ${names.join(', ')}.` : '';
  if (!verification || !verification.checked) return names.length ? { level: 'warn', text: `Yanıtta sayı yok.${nameNote}` } : { level: 'neutral', text: 'Yanıtta denetlenecek sayı yok.' };
  if (!verification.unverified.length && !names.length) return { level: 'ok', text: `${verification.checked} sayının tamamı veritabanı sonuçlarıyla eşleşti.` };
  if (!verification.unverified.length) return { level: 'warn', text: `${verification.checked} sayı eşleşti.${nameNote}` };
  return { level: 'warn', text: `${verification.verified}/${verification.checked} sayı eşleşti. Doğrulanamayan: ${verification.unverified.join(', ')}.${nameNote}` };
}

const money = value => (Number.isFinite(value) ? `€${(value / 1e6).toLocaleString('tr-TR', { maximumFractionDigits: 1 })} mn` : '—');

// Deterministic database cards for the players named in the question (never written by the language model).
export function factCards(facts) {
  if (!facts || !facts.length) return '';
  return `<div class="fact-cards">${facts.map(f => `<div class="fact-card"><span class="fact-kicker">Veritabanı kaydı · ${e(f.sezon)}</span><strong>${e(f.oyuncu)}</strong><span>${e(f.kulup)} · ${e(f.lig)} · ${e(f.mevki || '')}${f.yas ? ` · ${e(f.yas)} yaş` : ''}</span><span>${e(f.dakika ?? '—')} dk · ${e(f.gol ?? '—')} gol · ${e(f.asist ?? '—')} asist</span><span>Değer: ${money(f.deger?.eur)}${f.deger?.turu ? ` (${e(f.deger.turu)}${f.deger.tarih ? `, ${e(f.deger.tarih)}` : ''})` : ''}</span></div>`).join('')}</div>`;
}

export function argumentsText(args) {
  return Object.entries(args || {}).map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(', ') : value}`).join(' · ') || 'parametresiz';
}

function loadHistory() {
  try { const data = JSON.parse(sessionStorage.getItem(STORAGE_KEY) || '[]'); return Array.isArray(data) ? data : []; } catch { return []; }
}


const CHAT_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v11H9l-5 4z"/><path d="M8 9.5h8M8 12.5h5"/></svg>';
const CLOSE_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>';
const EXPAND_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7"/></svg>';
const SHRINK_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 10h-6V4M4 14h6v6M14 10l7-7M10 14l-7 7"/></svg>';

// Floating chat launcher (bottom right) with a messenger-style panel. Available on every page.
export function initAssistant() {
  const root = document.createElement('div');
  root.className = 'chat-widget';
  root.innerHTML = `<section id="chat-panel" class="chat-panel" role="dialog" aria-modal="false" aria-labelledby="chat-panel-title" hidden>
      <header class="chat-panel-head"><div class="chat-avatar" aria-hidden="true">${CHAT_ICON}</div><div class="chat-panel-title"><h2 id="chat-panel-title">saha<span>.</span> asistan</h2><p id="chat-status" class="chat-status" role="status"><span class="status-dot"></span>Durum denetleniyor…</p></div>
        <div class="chat-head-actions"><button type="button" id="chat-clear" class="chat-icon-button" title="Sohbeti temizle"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 7h14M10 11v6m4-6v6M7 7l1 13h8l1-13M9 7V4h6v3"/></svg><span class="sr-only">Sohbeti temizle</span></button><button type="button" id="chat-expand" class="chat-icon-button" title="Büyüt" aria-pressed="false">${EXPAND_ICON}<span class="sr-only">Paneli büyüt</span></button><button type="button" id="chat-close" class="chat-icon-button" title="Kapat">${CLOSE_ICON}<span class="sr-only">Asistanı kapat</span></button></div></header>
      <div id="chat-log" class="chat-log" aria-live="polite"></div>
      <form id="chat-form" class="chat-form"><label class="sr-only" for="chat-input">Soru</label><textarea id="chat-input" rows="1" maxlength="1000" placeholder="Oyuncu, kadro veya sonuçlar hakkında sor…"></textarea><button id="chat-send" type="submit" class="chat-send" title="Gönder"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12 20 4l-6 16-3-7z"/></svg><span class="sr-only">Gönder</span></button></form>
      <p class="chat-foot">Yerel model · yanıtlar veritabanı araçlarından gelir, sayılar otomatik denetlenir.</p>
    </section>
    <button type="button" id="chat-fab" class="chat-fab" aria-controls="chat-panel" aria-expanded="false" title="Yapay zekâ asistanı">${CHAT_ICON}<span class="chat-fab-close" aria-hidden="true">${CLOSE_ICON}</span><span id="chat-unread" class="chat-unread" hidden></span><span class="sr-only">Asistanı aç</span></button>`;
  document.body.append(root);
  const $ = selector => root.querySelector(selector);
  const panel = $('#chat-panel'), fab = $('#chat-fab'), log = $('#chat-log'), input = $('#chat-input');
  let messages = loadHistory();
  let busy = false;
  let unread = 0;

  function render() {
    if (!messages.length) {
      log.innerHTML = `<div class="chat-empty"><strong>Merhaba 👋</strong><p>Veriye doğal dilde sor. Yanıtlar bu bilgisayarda üretildiği için yarım dakikayı bulabilir.</p><div class="chat-examples">${EXAMPLES.map(q => `<button type="button" class="chat-example">${e(q)}</button>`).join('')}</div></div>`;
      return;
    }
    log.innerHTML = messages.map(message => {
      if (message.role === 'user') return `<div class="chat-msg user"><div class="bubble">${e(message.content)}</div></div>`;
      if (message.error) return `<div class="chat-msg assistant"><div class="bubble error-panel" role="alert">${e(message.content)}</div></div>`;
      const check = verificationText(message.verification);
      const tools = (message.tools || []).map(step => `<li class="${step.ok ? '' : 'failed'}"><strong>${e(TOOL_TR[step.tool] || step.tool)}</strong> <span>${e(argumentsText(step.arguments))}</span>${step.ok ? '' : ` <em>${e(step.error || 'hata')}</em>`}</li>`).join('');
      return `<div class="chat-msg assistant"><div class="bubble">${renderMarkdown(message.content)}${factCards(message.facts)}<div class="chat-meta"><span class="check ${check.level}">${e(check.text)}</span>${tools ? `<details><summary>Kullanılan araçlar (${message.tools.length}) · ${e(message.seconds)} sn</summary><ul class="chat-tools">${tools}</ul></details>` : `<span class="muted">Araç kullanılmadı · ${e(message.seconds)} sn</span>`}</div></div></div>`;
    }).join('') + (busy ? '<div class="chat-msg assistant"><div class="bubble thinking"><span></span><span></span><span></span> Veritabanı sorgulanıyor… <b id="chat-timer">0</b> sn</div></div>' : '');
    log.scrollTop = log.scrollHeight;
  }

  function save() { try { sessionStorage.setItem(STORAGE_KEY, JSON.stringify(messages.slice(-30))); } catch { /* storage disabled */ } }

  async function checkStatus() {
    const box = $('#chat-status');
    try {
      if (!['127.0.0.1', 'localhost'].includes(location.hostname)) throw new Error('Asistan yalnız yerel uygulamada çalışır.');
      const response = await fetch(`${API}/chat/status`, { signal: AbortSignal.timeout(4000) });
      const status = await response.json();
      const ready = status.ollama && status.model_installed;
      box.className = `chat-status ${ready ? 'ready' : 'warn'}`;
      box.innerHTML = `<span class="status-dot"></span>${ready ? `Çevrimiçi · ${e(status.model)}` : e(status.message)}`;
    } catch (error) {
      box.className = 'chat-status warn';
      box.innerHTML = `<span class="status-dot"></span>${e(error.message === 'Failed to fetch' ? 'Yerel servis kapalı (npm run dev).' : error.message)}`;
    }
  }

  function setUnread(count) {
    unread = count;
    $('#chat-unread').hidden = !unread;
    $('#chat-unread').textContent = unread;
  }

  function open() {
    panel.hidden = false;
    root.classList.add('open');
    fab.setAttribute('aria-expanded', 'true');
    setUnread(0);
    checkStatus(); render();
    setTimeout(() => input.focus(), 50);
  }

  function close() {
    panel.hidden = true;
    root.classList.remove('open');
    fab.setAttribute('aria-expanded', 'false');
    fab.focus();
  }

  async function ask(question) {
    const text = question.trim();
    if (!text || busy) return;
    messages.push({ role: 'user', content: text });
    busy = true; input.value = ''; input.style.height = ''; $('#chat-send').disabled = true;
    render();
    const started = Date.now();
    const timer = setInterval(() => { const node = root.querySelector('#chat-timer'); if (node) node.textContent = Math.round((Date.now() - started) / 1000); }, 1000);
    try {
      const history = messages.filter(m => !m.error).slice(-MAX_SENT).map(m => ({ role: m.role, content: m.content }));
      const response = await fetch(`${API}/chat`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ messages: history }), signal: AbortSignal.timeout(540000) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Asistan yanıt veremedi.');
      messages.push({ role: 'assistant', content: data.answer, tools: data.tools, verification: data.verification, seconds: data.seconds, model: data.model, facts: data.facts });
    } catch (error) {
      const message = error.name === 'TimeoutError' ? 'Yanıt 9 dakikada gelmedi.' : error.message === 'Failed to fetch' ? 'Yerel hesaplama servisine ulaşılamadı.' : error.message;
      messages.push({ role: 'assistant', content: message, error: true });
    } finally {
      clearInterval(timer);
      busy = false; $('#chat-send').disabled = false;
      save(); render();
      if (panel.hidden) setUnread(unread + 1); else input.focus();
    }
  }

  fab.addEventListener('click', () => (panel.hidden ? open() : close()));
  $('#chat-close').addEventListener('click', close);
  $('#chat-expand').addEventListener('click', () => {
    const expanded = root.classList.toggle('expanded');
    $('#chat-expand').setAttribute('aria-pressed', String(expanded));
    $('#chat-expand').innerHTML = (expanded ? SHRINK_ICON : EXPAND_ICON) + `<span class="sr-only">${expanded ? 'Paneli küçült' : 'Paneli büyüt'}</span>`;
    $('#chat-expand').title = expanded ? 'Küçült' : 'Büyüt';
    log.scrollTop = log.scrollHeight;
  });
  $('#chat-clear').addEventListener('click', () => { if (busy) return; messages = []; save(); render(); input.focus(); });
  $('#chat-form').addEventListener('submit', event => { event.preventDefault(); ask(input.value); });
  input.addEventListener('keydown', event => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); ask(input.value); } });
  input.addEventListener('input', () => { input.style.height = ''; input.style.height = `${Math.min(input.scrollHeight, 120)}px`; });
  log.addEventListener('click', event => { const example = event.target.closest('.chat-example'); if (example) ask(example.textContent); });
  document.addEventListener('keydown', event => { if (event.key === 'Escape' && !panel.hidden && !document.querySelector('dialog[open]')) close(); });
  render();
  return { open, ask: question => { open(); ask(question); } };
}
