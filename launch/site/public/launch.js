'use strict';

// Update productHuntUrl after the Product Hunt listing is published.
// Leave it empty before launch: the launch badges then scroll to the launch section.
const SCRIBE_LAUNCH = {
  githubUrl: 'https://github.com/Quantico-code/scribe',
  productHuntUrl: '',
  launchIso: '2026-12-18T08:01:00Z'
};

(function () {
  document.querySelectorAll('[data-gh]').forEach(a => { a.href = SCRIBE_LAUNCH.githubUrl; });
  if (SCRIBE_LAUNCH.productHuntUrl) {
    document.querySelectorAll('[data-ph-link]').forEach(a => {
      a.href = SCRIBE_LAUNCH.productHuntUrl;
      a.target = '_blank';
      a.rel = 'noopener';
    });
    const cta = document.getElementById('ph-cta');
    if (cta) {
      cta.textContent = 'View Scribe on Product Hunt';
      cta.hidden = false;
    }
  }

  const hasListing = Boolean(SCRIBE_LAUNCH.productHuntUrl);
  const target = Date.parse(SCRIBE_LAUNCH.launchIso);
  const ids = ['cd-days', 'cd-hours', 'cd-mins', 'cd-secs', 'lc-days', 'lc-hours', 'lc-mins', 'lc-secs'];
  const pad = n => String(n).padStart(2, '0');

  function setText(id, text) {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  }

  function renderCountdown() {
    const remaining = target - Date.now();
    const live = remaining <= 0;
    const total = Math.max(0, Math.floor(remaining / 1000));
    const days = Math.floor(total / 86400);
    const hours = Math.floor((total % 86400) / 3600);
    const mins = Math.floor((total % 3600) / 60);
    const secs = total % 60;
    setText('cd-days', pad(days));
    setText('cd-hours', pad(hours));
    setText('cd-mins', pad(mins));
    setText('cd-secs', pad(secs));
    setText('lc-days', pad(days));
    setText('lc-hours', pad(hours));
    setText('lc-mins', pad(mins));
    setText('lc-secs', pad(secs));
    if (live) {
      document.body.classList.add('is-live');
      setText('hc-label-text', hasListing ? 'Launch day on Product Hunt is here' : 'Launch day on Product Hunt');
      setText('lc-status', 'Launch day · December 18, 2026');
      const lcLabel = document.querySelector('.lc-label');
      if (lcLabel) {
        lcLabel.textContent = hasListing
          ? 'Scribe is live on Product Hunt today'
          : 'Scribe launches on Product Hunt today';
      }
      const launchBadge = document.querySelector('.launch-badge');
      if (launchBadge && hasListing) {
        launchBadge.innerHTML = '<span class="ph-mark small-ph" aria-hidden="true">P</span> Live on Product Hunt · December 18, 2026';
      }
    }
  }

  renderCountdown();
  setInterval(renderCountdown, 1000);
})();
