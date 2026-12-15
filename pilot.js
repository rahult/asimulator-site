'use strict';
const preview = document.querySelector('.preview');
const viewport = preview.querySelector('.trace-window');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
let animation;
function play(trace) {
  cancelAnimationFrame(animation);
  if (reducedMotion.matches) {
    trace.render(170, false);
    return;
  }
  const start = performance.now();
  function advance(now) {
    const time = Math.min(170, 100 + (now - start) / 55);
    trace.render(time, time < 170);
    if (time < 170) animation = requestAnimationFrame(advance);
  }
  animation = requestAnimationFrame(advance);
}
fetch(new URL('/api/demo/ledger',preview.href))
  .then(response => {
    if (!response.ok) throw new Error('Demo unavailable');
    return response.json();
  })
  .then(data => {
    const trace = new TransactionTrace(preview.querySelector('svg'),data.messages);
    play(trace);
    preview.addEventListener('pointerenter', () => play(trace));
    preview.addEventListener('focus', () => play(trace));
    reducedMotion.addEventListener('change', () => play(trace));
  })
  .catch(() => {
    viewport.hidden = true;
    preview.querySelector('.fallback').hidden = false;
  });

const cases = JSON.parse(document.getElementById('cases').textContent);
const buttons = document.querySelectorAll('[data-case]');
function showCase(name) {
  const sample = cases[name];
  const run = document.querySelector('.run');
  run.dataset.verdict = sample.verdict;
  for (const button of buttons) {
    button.setAttribute('aria-pressed', String(button.dataset.case === name));
  }
  run.querySelectorAll('.flow div').forEach((slot, i) => {
    const [key, count, ack] = sample.deliveries[i] || [];
    const repeated = sample.deliveries.slice(0, i).some(d => d[0] === key);
    slot.querySelector('b').textContent = key ? key + (repeated ? ' ↻' : '') : '—';
    slot.querySelector('span').textContent = !key ? 'Missing' : !ack ? 'No ACK' : count === 1 ? '1 effect' : count + ' effects';
    slot.classList.toggle('problem', !key || !ack || count !== 1 || (i === 1 && repeated));
  });
  for (const key of ['A','B']) {
    const values = sample.rows.filter(row => row[0] === key).map(row => row[1]);
    const cell = document.getElementById('observed-' + key.toLowerCase());
    cell.textContent = values.length ? values.join(' + ') : 'Absent';
    cell.classList.toggle('problem', values.length !== 1 || values[0] !== 554);
  }
  document.getElementById('verdict').textContent = sample.verdict;
  document.getElementById('exit').textContent = 'exit ' + sample.code;
  document.getElementById('reason').textContent = sample.reason;
}
for (const button of buttons) button.addEventListener('click', () => showCase(button.dataset.case));
showCase('good');

const copy = document.getElementById('copy-install');
copy.addEventListener('click', async () => {
  const code = document.getElementById('install-code');
  try {
    await navigator.clipboard.writeText(code.textContent);
    copy.textContent = 'Copied';
  } catch {
    const range = document.createRange();
    range.selectNodeContents(code);
    window.getSelection().removeAllRanges();
    window.getSelection().addRange(range);
    copy.textContent = 'Selected · copy manually';
  }
  setTimeout(() => { copy.textContent = 'Copy commands'; }, 2600);
});
