// ==UserScript==
// @name         clang-tidy agentic review link
// @namespace    https://clang-tidy.com/agentic-review/
// @version      1.0.0
// @description  On llvm/llvm-project PR pages, link to the PR's automated clang-tidy review, if one exists.
// @match        https://github.com/llvm/llvm-project/*
// @connect      clang-tidy.com
// @grant        GM_xmlhttpRequest
// @run-at       document-idle
// @updateURL    https://clang-tidy.com/agentic-review/agentic-review.user.js
// @downloadURL  https://clang-tidy.com/agentic-review/agentic-review.user.js
// ==/UserScript==

// Read-only: fetches the site's reviews.json and adds a link to the page.
// Bump @version whenever this file changes so installed copies update.

(function () {
  'use strict';

  const SITE = 'https://clang-tidy.com/agentic-review/';
  const BUTTON_ID = 'agentic-review-link';
  const COLORS = {
    'APPROVE': ['#dafbe1', '#116329'],
    'COMMENT': ['#fff8c5', '#7d4e00'],
    'REQUEST CHANGES': ['#ffebe9', '#a40e26'],
  };
  const MAX_AGE_MS = 10 * 60 * 1000;

  let index = null;      // {number: review}
  let fetchedAt = 0;
  let pending = null;

  function loadIndex() {
    if (index && Date.now() - fetchedAt < MAX_AGE_MS) return Promise.resolve(index);
    if (pending) return pending;
    pending = new Promise((resolve) => {
      GM_xmlhttpRequest({
        method: 'GET',
        url: SITE + 'reviews.json',
        headers: { 'Cache-Control': 'no-cache' },
        onload(res) {
          try {
            index = {};
            for (const r of JSON.parse(res.responseText)) index[r.number] = r;
            fetchedAt = Date.now();
          } catch (e) {
            index = index || {};
          }
          resolve(index);
        },
        onerror() { resolve(index || {}); },
      });
    }).finally(() => { pending = null; });
    return pending;
  }

  function prNumber() {
    const m = location.pathname.match(/^\/llvm\/llvm-project\/pull\/(\d+)/);
    return m ? Number(m[1]) : null;
  }

  function titleElement() {
    return document.querySelector('h1[class*="inlineTitle"]') ||
      document.querySelector('.gh-header-title') ||
      document.querySelector('main h1');
  }

  function button(review) {
    const [bg, fg] = COLORS[review.verdict] || ['#f6f8fa', '#1f2328'];
    const a = document.createElement('a');
    a.id = BUTTON_ID;
    a.dataset.pr = String(review.number);
    a.href = new URL(review.url, SITE).href;
    a.target = '_blank';
    a.rel = 'noopener';
    a.textContent = 'Review: ' + review.verdict;
    a.title = 'Automated clang-tidy review, updated ' + review.updated;
    Object.assign(a.style, {
      display: 'inline-block', marginLeft: '8px', padding: '2px 10px',
      borderRadius: '12px', background: bg, color: fg, fontSize: '12px',
      fontWeight: '600', lineHeight: '20px', whiteSpace: 'nowrap',
      verticalAlign: 'middle', textDecoration: 'none', alignSelf: 'center',
    });
    return a;
  }

  let running = false;
  async function update() {
    if (running) return;
    running = true;
    try {
      const number = prNumber();
      const existing = document.getElementById(BUTTON_ID);
      if (existing && existing.dataset.pr !== String(number)) existing.remove();
      if (!number || document.getElementById(BUTTON_ID)) return;
      const review = (await loadIndex())[number];
      const title = titleElement();
      // The page may have changed while the index loaded.
      if (!review || !title || prNumber() !== number ||
          document.getElementById(BUTTON_ID)) return;
      // The React PR page shows "#123" in a span after the h1; go after it.
      const suffix = title.nextElementSibling;
      if (suffix && /titleSuffix/.test(suffix.className)) suffix.after(button(review));
      else title.append(button(review));
    } finally {
      running = false;
    }
  }

  // GitHub navigates client-side and re-renders the header, so re-check
  // whenever the DOM changes (at most once per frame) or the URL changes.
  let scheduled = false;
  function schedule() {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(() => { scheduled = false; update(); });
  }
  new MutationObserver(schedule).observe(document.documentElement,
    { childList: true, subtree: true });
  for (const ev of ['turbo:load', 'popstate', 'pjax:end']) {
    window.addEventListener(ev, schedule);
    document.addEventListener(ev, schedule);
  }
  schedule();
})();
