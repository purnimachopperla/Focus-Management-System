// FocusFlow — Global JS
// Shared utilities used across all pages

// ── Flash toast (used by blocker page) ──────────────────────
window.showToast = function(msg) {
  let t = document.getElementById('toast');
  if (!t) {
    t = document.createElement('div');
    t.id = 'toast';
    t.className = 'toast';
    document.body.appendChild(t);
  }
  t.textContent = msg;
  t.classList.remove('hidden');
  t.classList.add('show');
  clearTimeout(t._timer);
  t._timer = setTimeout(() => {
    t.classList.remove('show');
    setTimeout(() => t.classList.add('hidden'), 300);
  }, 2500);
};

// ── Keyboard shortcut: Space to start/pause timer ───────────
document.addEventListener('keydown', e => {
  if (e.code === 'Space' && e.target.tagName !== 'INPUT') {
    e.preventDefault();
    const startBtn = document.getElementById('startBtn');
    const pauseBtn = document.getElementById('pauseBtn');
    if (startBtn && !startBtn.classList.contains('hidden')) startBtn.click();
    else if (pauseBtn && !pauseBtn.classList.contains('hidden')) pauseBtn.click();
  }
});

// ── Fade-in on page load ─────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  document.body.style.opacity = '0';
  document.body.style.transition = 'opacity .3s ease';
  requestAnimationFrame(() => {
    document.body.style.opacity = '1';
  });
});

// ── Dashboard: pass now_hour ─────────────────────────────────
// Jinja handles this server-side via context_processor (see app.py)