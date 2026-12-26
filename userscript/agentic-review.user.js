// ==UserScript==
// @name         clang-tidy agentic review link
// @namespace    https://clang-tidy.com/agentic-review/
// @version      2.6.0
// @description  Show CTIT results and local clang-tidy review comments on LLVM pull requests.
// @match        https://github.com/llvm/llvm-project/*
// @connect      clang-tidy.com
// @connect      raw.githubusercontent.com
// @connect      github.com
// @connect      patch-diff.githubusercontent.com
// @grant        GM_xmlhttpRequest
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_addStyle
// @run-at       document-idle
// @updateURL    https://clang-tidy.com/agentic-review/agentic-review.user.js
// @downloadURL  https://clang-tidy.com/agentic-review/agentic-review.user.js
// ==/UserScript==

// Read-only: comments exist only in the browser, never as GitHub reviews.
// Bump @version whenever this file changes so installed copies update.

(function () {
  'use strict';

  const SITE = 'https://clang-tidy.com/agentic-review/';
  const RAW = 'https://raw.githubusercontent.com/clang-tidy-infra/agentic-review/main/';

  function request(url, binary = false) {
    return new Promise(resolve => {
      const fail = () => resolve(null);
      GM_xmlhttpRequest({
        method: 'GET', url, anonymous: true, timeout: 8000, responseType: binary ? 'arraybuffer' : 'text',
        onerror: fail, ontimeout: fail, onabort: fail,
        onload(res) {
          if (res.status !== 200) return fail();
          try {
            resolve(binary ? res.response : JSON.parse(res.responseText));
          } catch { fail(); }
        },
      });
    });
  }

  async function loadReview(number) {
    const file = `reviews/json/${number}.json`;
    // main may be ahead of Pages. Keep the title link for Markdown-only reviews.
    for (const base of [RAW, SITE]) {
      const data = await request(base + file).catch(() => null);
      if ([1, 2].includes(data?.version) && data.pr === number && Array.isArray(data.findings)) {
        return { ...data, number, updated: data.reviewed_at };
      }
    }
    const index = await request(SITE + 'reviews.json');
    if (!Array.isArray(index)) throw new Error('Review index unavailable');
    return index.find(r => r.number === number);
  }

  function titleElement() {
    for (const selector of ['h1[class*="inlineTitle"], .gh-header-title', 'main h1']) {
      const title = Array.from(document.querySelectorAll(selector)).find(h => h.getClientRects().length);
      if (title) return title;
    }
  }

  function mount(panel, title) {
    if (!title) return;
    const header = title.closest('.gh-header-show') ? title.parentElement : title;
    const suffix = header.nextElementSibling;
    const target = suffix?.classList.value.includes('titleSuffix') ? suffix : header;
    if (target.nextElementSibling !== panel) target.after(panel);
  }

  function button(review) {
    const a = link(`AI Review: ${review.verdict}`, `${SITE}${review.number}.html`);
    a.id = 'agentic-review-link';
    a.dataset.pr = String(review.number);
    a.dataset.verdict = review.verdict;
    a.title = 'Automated clang-tidy review, updated ' + review.updated;
    return a;
  }

  GM_addStyle(`
    .ar-card {background:var(--bgColor-default,#fff);color:var(--fgColor-default,#1f2328);
      border:1px solid var(--borderColor-default,#d1d9e0);border-radius:10px;font:14px/1.5 system-ui,sans-serif;text-align:left}
    .ar-panel {margin:6px 0 10px;font:13px/1.5 system-ui,sans-serif;color:var(--fgColor-default,#1f2328)}
    .ar-tools {display:flex;align-items:center;gap:6px;flex-wrap:wrap}
    .ar-files > .ar-tools,.ar-files .ar-pair {justify-content:center}
    .ar-files > :not(.ar-tools) {margin-inline:auto;text-align:left}
    .ar-pair {display:inline-flex;align-items:center;gap:4px;max-width:100%;flex-wrap:wrap}
    .ar-pair:empty {display:none}
    .ar-tools > span {color:var(--fgColor-attention,#9a6700)}
    .ar-tools .ar-outdated {background:var(--bgColor-attention-muted,#fff8c5);font-weight:600;
      padding:3px 8px;border-radius:6px}
    .ar-old {margin-top:8px;padding:10px;border:1px solid var(--borderColor-attention-emphasis,#bf8700);
      border-radius:8px;max-width:min(900px,88vw);overflow-wrap:anywhere}
    .ar-tools button,.ar-tools select,.ar-copy {background:var(--bgColor-muted,#f6f8fa);color:inherit;padding:3px 8px;
      border:1px solid var(--borderColor-default,#d1d9e0);border-radius:6px;cursor:pointer;font:inherit}
    .ar-tools button:hover,.ar-copy:hover {border-color:var(--fgColor-accent,#0969da)}
    .ar-tools .ar-pair > *, .ar-ctit a.ar-issue {display:inline-flex;align-items:center;gap:4px;box-sizing:border-box;
      height:28px;padding:0 10px;border:1px solid transparent;border-radius:7px;cursor:pointer;white-space:nowrap;
      font:600 12px/18px system-ui,sans-serif;text-decoration:none;background:var(--bgColor-accent-muted,#ddf4ff);color:var(--fgColor-accent,#0969da)}
    .ar-pair > [data-verdict=APPROVE] {background:var(--bgColor-success-muted,#dafbe1);color:var(--fgColor-success,#116329)}
    .ar-pair > [data-verdict="REQUEST CHANGES"] {background:var(--bgColor-danger-muted,#ffebe9);color:var(--fgColor-danger,#a40e26)}
    .ar-pair > [data-verdict=COMMENT],.ar-pair > button.attention {background:var(--bgColor-attention-muted,#fff8c5);color:var(--fgColor-attention,#7d4e00)}
    .ar-tools .ar-pair > *:hover,.ar-ctit a.ar-issue:hover {border-color:currentColor;text-decoration:none}
    .ar-ctit {font:14px/1.5 system-ui,sans-serif;max-width:min(720px,88vw);overflow-wrap:anywhere;
      border:1px solid var(--borderColor-default,#d1d9e0);border-radius:8px;padding:12px 16px;margin-top:8px;max-height:55vh;overflow:auto}
    .ar-ctit.attention {border-left:4px solid var(--borderColor-attention-emphasis,#bf8700)}
    .ar-run {display:flex;align-items:center;gap:6px;justify-content:space-between;flex-wrap:wrap;margin-bottom:4px}
    .ar-run:not(:first-child) {margin-top:14px}
    .ar-run b {font-size:15px}
    .ar-ctit a.ar-issue {background:var(--bgColor-accent-emphasis,#0969da);color:var(--fgColor-onEmphasis,#fff)}
    @media(max-width:480px){.ar-tools .ar-pair > * {padding-inline:6px;font-size:11px}.ar-ctit {padding:10px}
      .ar-pair .ar-count-extra {display:none}}
    @media(max-width:355px){.ar-tools .ar-pair > * {padding-inline:3px;font-size:10px;gap:2px}}
    .ar-ctit summary {cursor:pointer;display:list-item;list-style:disclosure-closed inside;padding:5px 0}
    .ar-ctit details[open]>summary {list-style-type:disclosure-open}
    .ar-ctit details {border-top:1px solid var(--borderColor-muted,#d1d9e0)}
    .ar-ctit .ar-run-meta {margin-top:14px;padding-top:6px;border-top:1px solid var(--borderColor-default,#d1d9e0);
      font-size:12px;color:var(--fgColor-muted,#59636e)}
    .ar-run-meta > details {border-top:0}
    .ar-ctit small {display:block;color:var(--fgColor-muted,#59636e);font-size:13px;margin:4px 0}
    .ar-ctit article {margin:6px 0 12px 18px}
    .ar-ctit article a {font:12px/1.5 ui-monospace,monospace}
    .ar-ctit strong {color:var(--fgColor-attention,#9a6700)}
    .ar-actions {display:flow-root;padding:0 14px 10px;font-size:12px}
    .ar-copy {float:right;margin-left:6px;font-weight:600}
    .ar-actions summary {cursor:pointer;display:list-item;list-style:disclosure-closed inside;width:fit-content;line-height:26px;color:var(--fgColor-muted,#59636e)}
    .ar-actions h4 {clear:both;margin:12px 0 4px;font:600 13px/1.5 system-ui,sans-serif}
    .ar-actions .ar-body {padding:0;font-size:13px}
    .ar-actions ul {margin:0;padding-left:18px;list-style:disc}
    .ar-actions textarea {display:block;width:100%;margin-top:8px;clear:both;font:13px/1.5 monospace}
    .ar-tray {overflow:auto;max-height:52vh;max-width:min(900px,88vw)}
    .ar-card {margin:8px 12px;max-width:min(900px,88vw);white-space:normal;overflow-wrap:anywhere;
      border-left:4px solid var(--ar-color)}
    .ar-card[aria-current=true] {outline:2px solid var(--fgColor-accent,#0969da);outline-offset:1px}
    .ar-nav {position:fixed;right:16px;bottom:calc(16px + env(safe-area-inset-bottom));z-index:90;
      display:flex;align-items:center;padding:3px;border:1px solid var(--borderColor-default,#d1d9e0);border-radius:12px;
      background:var(--bgColor-default,#fff);color:var(--fgColor-default,#1f2328);box-shadow:0 3px 14px #0003;
      font:600 13px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}
    .ar-nav span {min-width:50px;text-align:center}
    .ar-nav button {border:0;border-radius:8px;background:transparent;color:inherit;font-size:20px;width:36px;height:36px;cursor:pointer}
    .ar-nav button:hover {background:var(--bgColor-accent-muted,#ddf4ff);color:var(--fgColor-accent,#0969da)}
    @media(max-width:767px){.ar-nav {right:8px;bottom:calc(8px + env(safe-area-inset-bottom))}}
    .ar-card > summary {display:list-item;list-style:disclosure-closed inside;cursor:pointer;padding:8px 12px;
      font-size:12px;color:var(--fgColor-muted,#59636e);background:var(--bgColor-muted,#f6f8fa);border-radius:6px}
    .ar-card[open] > summary,.ar-actions details[open] > summary {list-style-type:disclosure-open}
    .ar-card > summary b {color:var(--ar-color);text-transform:capitalize}
    .ar-body {white-space:pre-wrap;padding:10px 14px}
    .ar-body code,.ar-body pre {font:13px/1.5 ui-monospace,monospace;background:var(--bgColor-muted,#f6f8fa);padding:2px 4px;border-radius:4px}
    .ar-body code {color:var(--fgColor-accent,#0969da);white-space:pre-wrap}
    .ar-body pre code {padding:0;color:inherit}
    .ar-body .pl-k {color:var(--color-prettylights-syntax-keyword,var(--fgColor-danger,#cf222e))}
    .ar-body .pl-s {color:var(--color-prettylights-syntax-string,var(--fgColor-accent,#0969da))}
    .ar-body .pl-c {color:var(--fgColor-muted,#59636e)}
    .ar-body pre {padding:10px;overflow:auto;white-space:pre-wrap;margin:0}
  `);

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text) node.textContent = text;
    return node;
  }

  // Render a small Markdown subset. Unrecognized markup stays literal text.
  function prose(text) {
    const block = el('div', 'ar-body');
    let offset = 0;
    for (const m of text.matchAll(/```[^\n]*\n([\s\S]*?)```|`([^`\n]+)`|\*\*([^*\n]+)\*\*|\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/g)) {
      block.append(text.slice(offset, m.index));
      if (m[1] != null) {
        const pre = el('pre');
        const code = el('code');
        const tokens = /\/\/[^\n]*|"(?:\\.|[^"\\\n])*"|\b(?:auto|bool|class|const|constexpr|false|if|int|nullptr|operator|return|struct|template|true|void)\b/g;
        let start = 0;
        for (const token of m[1].matchAll(tokens)) {
          const word = token[0];
          code.append(m[1].slice(start, token.index), el('span', word.startsWith('/') ? 'pl-c' : word.startsWith('"') ? 'pl-s' : 'pl-k', word));
          start = token.index + word.length;
        }
        code.append(m[1].slice(start));
        pre.append(code);
        block.append(pre);
      } else if (m[2]) block.append(el('code', '', m[2]));
      else if (m[3]) block.append(el('strong', '', m[3]));
      else {
        const a = el('a', '', m[4]);
        a.href = m[5]; // Only HTTP(S) URLs match the Markdown link above.
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        block.append(a);
      }
      offset = m.index + m[0].length;
    }
    block.append(text.slice(offset));
    return block;
  }

  const colors = {critical: 'var(--fgColor-danger,#cf222e)', suggestion: 'var(--fgColor-attention,#9a6700)', nit: 'var(--fgColor-accent,#0969da)'};
  const sections = {
    reasoning: 'Why this happens', reproducer: 'Reproducer', suggested_fix: 'Suggested fix',
    verification: 'Verification', references: 'References',
  };

  function actions(comment, evidence) {
    const block = el('div', 'ar-actions');
    const copy = el('button', 'ar-copy', 'Copy comment');
    copy.type = 'button';
    const text = `AI-generated review\n\n${comment}`;
    const manual = el('textarea');
    manual.readOnly = true;
    manual.rows = 5;
    manual.setAttribute('aria-label', 'Copy manually');
    manual.value = text;
    let reset;
    copy.onclick = async () => {
      clearTimeout(reset);
      manual.remove();
      try {
        await navigator.clipboard.writeText(text);
        copy.textContent = 'Copied';
      } catch {
        copy.textContent = 'Copy manually';
        block.append(manual);
        manual.focus();
        manual.select();
      }
      reset = setTimeout(() => { copy.textContent = 'Copy comment'; }, 3000);
    };
    block.append(copy);
    if (evidence) {
      const extra = details('Technical details');
      for (const [key, title] of Object.entries(sections)) {
        const value = evidence[key];
        if (typeof value !== 'string' || !value.trim()) continue;
        extra.append(el('h4', '', title));
        const lines = value.trim().split('\n');
        if (key === 'references' && lines.every(line => /^[-*] /.test(line))) {
          const list = el('ul');
          for (const line of lines) {
            const item = el('li');
            item.append(prose(line.slice(2)));
            list.append(item);
          }
          extra.append(list);
        } else extra.append(prose(value));
      }
      if (extra.childElementCount > 1) block.append(extra);
    }
    return block;
  }

  function card(f, open, save, revision) {
    const node = el('details', 'ar-card');
    node.style.setProperty('--ar-color', colors[f.severity]);
    const heading = el('summary');
    const range = f.start_line ? `${f.start_line}–${f.line}` : f.line;
    const location = f.path ? f.path.split('/').pop() + (range ? `:${range}` : '') : 'Pull request';
    heading.title = f.path || location;
    heading.append(el('b', '', f.severity), ` · ${f.category} · ${location} · AI review`);
    const legacy = [f.body, f.suggestion].filter(Boolean).join('\n\n');
    const disclosure = /^(?:AI-generated review[ \t]*\r?\n\s*)+/;
    const draft = f.suggested_comment?.trim().replace(disclosure, '');
    const comment = f.comment ?? (draft || legacy.replace(disclosure, ''));
    const evidence = f.details ?? (draft && {reasoning: f.body, suggested_fix: f.suggestion});
    node.append(heading, prose(comment), actions(comment, evidence));
    if (revision && f.path) {
      const link = el('a', 'ar-body', f.path + (range ? `:${range}` : ''));
      const lines = f.line ? `#L${f.start_line ?? f.line}` + (f.start_line ? `-L${f.line}` : '') : '';
      link.href = `/llvm/llvm-project/blob/${revision}/${f.path}${lines}`;
      link.target = '_blank';
      heading.after(link);
    }
    node.open = open;
    if (save) node.ontoggle = () => save(f.id, node.open);
    return node;
  }

  async function sha256(data) {
    const bytes = await crypto.subtle.digest('SHA-256', data);
    return Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, '0')).join('');
  }

  // GitHub uses the SHA-256 of the repository-relative path in diff permalinks.
  async function anchor(f) {
    if (!f.line) return null;
    const hash = await sha256(new TextEncoder().encode(f.path));
    return `diff-${hash}${f.side[0]}${f.start_line ?? f.line}`;
  }

  const embeddedData = 'script[data-target="react-app.embeddedData"]';
  function reactHead(script, number) {
    if (!script) return;
    let payload;
    try {
      payload = JSON.parse(script.textContent).payload;
    } catch { return; }
    const pr = payload?.pullRequestsLayoutRoute?.pullRequest;
    if (Number(pr?.number) !== number) return;
    const comparison = payload.pullRequestsChangesRoute?.comparison;
    if (comparison?.selectedRange?.headOid) return comparison.selectedRange.headOid;
    if (new URLSearchParams(location.search).has('commits')) return;
    return comparison?.fullDiff?.headOid || pr.headSha;
  }

  // Soft navigation can leave the previous route's embedded data in the DOM.
  // Read the public conversation as a fallback only for the full PR diff.
  async function publicHead(number) {
    const response = await fetch(`/llvm/llvm-project/pull/${number}`, {credentials: 'omit'});
    if (!response.ok) return;
    const doc = new DOMParser().parseFromString(await response.text(), 'text/html');
    return reactHead(doc.querySelector(embeddedData), number);
  }

  function diffHead(number) {
    const toc = document.querySelector(`[src*="/pull/${number}/show_toc?"]`);
    const classicHead = toc && new URL(toc.getAttribute('src'), location.href).searchParams.get('sha2');
    if (classicHead) return classicHead;
    const script = document.querySelector(embeddedData);
    if (page.script !== script) {
      page.script = script;
      page.embeddedHead = reactHead(script, number);
    }
    if (page.embeddedHead) return page.embeddedHead;
    if (new URLSearchParams(location.search).has('commits')) return;
    if (!page.checking) {
      const active = page;
      active.checking = true;
      publicHead(number).then(head => {
        active.publicHead = head;
      }).catch(() => { /* Keep comments hidden without a verified SHA. */ }).finally(() => {
        active.checked = true;
        if (active === page) schedule();
      });
    }
    return page.publicHead;
  }

  function overlay(review, ids, panel, tools) {
    const key = `review:${review.number}`;
    const state = GM_getValue(key, { closed: [], filter: '', hidden: false });
    const tray = el('div', 'ar-tray');
    tray.hidden = true;
    panel.append(tray);
    const items = (review.findings || []).map((f, i) => ({
      f, id: ids[i], node: card(f, !state.closed.includes(f.id), save),
    }));
    function save(id, open) {
      if (id && state.closed.includes(id) !== open) return;
      state.closed = items.filter(x => !x.node.open).map(x => x.f.id);
      GM_setValue(key, state);
    }
    function action(label, handler) {
      const btn = el('button', '', label);
      btn.type = 'button';
      btn.onclick = handler;
      return btn;
    }
    const filter = el('select');
    filter.setAttribute('aria-label', 'Filter by severity');
    filter.add(new Option(`All (${items.length})`, ''));
    for (const level of Object.keys(colors)) {
      const count = items.filter(x => x.f.severity === level).length;
      if (count) filter.add(new Option(`${level} (${count})`, level));
    }
    filter.value = state.filter;
    if (filter.selectedIndex < 0) filter.selectedIndex = 0;
    state.filter = filter.value;
    filter.onchange = () => { state.filter = filter.value; save(); render(); };
    const visible = () => items.filter(x => !state.filter || x.f.severity === state.filter);
    function expand(open) {
      for (const x of visible()) x.node.open = open;
      save();
    }
    const nav = el('nav', 'ar-nav');
    nav.setAttribute('aria-label', 'AI review findings');
    const count = el('span');
    count.setAttribute('aria-live', 'polite');
    function arrowButton(step, arrow, label) {
      const btn = action(arrow, () => jump(step));
      btn.title = label;
      btn.setAttribute('aria-label', label);
      return btn;
    }
    nav.append(arrowButton(-1, '↑', 'Previous finding'), count, arrowButton(1, '↓', 'Next finding'));
    let nodes = [], current;
    function select(node, offset = nodes.indexOf(node) + 1) {
      if (current !== node) {
        current?.removeAttribute('aria-current');
        current = node;
        current?.setAttribute('aria-current', 'true');
      }
      const text = `${offset} / ${nodes.length}`;
      if (count.textContent !== text) count.textContent = text;
    }
    // Leave room for GitHub's sticky toolbar and the wrapping file header.
    function position() {
      const guide = innerWidth < 768 ? 180 : Math.max(140, innerHeight * 0.28);
      const passed = nodes.filter(node => !tray.contains(node) && node.getBoundingClientRect().top <= guide + 2);
      return {guide, passed};
    }
    function onScroll() {
      if (!nodes.length) return;
      if (current) {
        const rect = current.getBoundingClientRect();
        if (tray.contains(current) && rect.bottom > 0 && rect.top < innerHeight) return;
        // The last finding may not have enough content below it to reach the guide.
        if (rect.top > 0 && rect.top < innerHeight && scrollY + innerHeight >= document.documentElement.scrollHeight - 1) return;
      }
      const {guide, passed} = position();
      const last = passed.at(-1);
      select(last && last.getBoundingClientRect().bottom >= guide ? last : undefined, passed.length);
    }
    function jump(step) {
      const {guide, passed} = position();
      const index = current ? nodes.indexOf(current) + step : passed.length + (step < 0 ? -1 : 0);
      const node = nodes[(index + nodes.length) % nodes.length];
      tray.hidden = !tray.contains(node);
      node.open = true;
      select(node);
      if (!tray.hidden) tray.scrollTop += node.getBoundingClientRect().top - tray.getBoundingClientRect().top - 8;
      window.scrollBy({top: node.getBoundingClientRect().top - guide, behavior: 'instant'});
    }
    window.addEventListener('scroll', onScroll, {passive: true});
    const more = action('', () => { tray.hidden = !tray.hidden; onScroll(); });
    const hide = action('Hide review', () => { state.hidden = !state.hidden; save(); render(); });
    const controls = [filter, action('Expand all', () => expand(true)), action('Collapse all', () => expand(false)), more];
    const status = el('span');
    const old = el('div', 'ar-old');
    old.hidden = true;
    const toggleOld = action('Show old review', () => {
      if (!old.childElementCount) {
        old.append(el('strong', '', `Outdated review for ${review.head_sha} · ${review.verdict}`));
        if (review.summary) old.append(prose(review.summary));
        if (!review.findings) {
          const link = el('a', '', 'Open full review');
          link.href = `${SITE}${review.number}.html`;
          old.append(el('p', '', 'Inline data unavailable.'), link);
        } else if (!items.length) {
          old.append(el('p', '', 'No findings in this review.'));
        } else {
          for (const {f} of items) old.append(card(f, true, null, review.head_sha));
        }
      }
      showOld(old.hidden);
    });
    function showOld(show) {
      old.hidden = !show;
      toggleOld.textContent = show ? 'Hide old review' : 'Show old review';
      toggleOld.setAttribute('aria-expanded', String(show));
    }
    showOld(false);
    tools.append(status, toggleOld, ...controls, hide);
    panel.append(old);

    function render() {
      const head = diffHead(review.number);
      const known = /^[a-f0-9]{40}$/.test(head) && /^[a-f0-9]{40}$/.test(review.head_sha);
      const stale = known && head !== review.head_sha;
      const warning = !known ? (page.checking && !page.checked ? 'Checking diff…' : 'Cannot verify diff')
        : stale ? `Review outdated · ${review.head_sha.slice(0, 7)}` : '';
      status.classList.toggle('ar-outdated', stale);
      status.hidden = !warning;
      if (status.textContent !== warning) status.textContent = warning;
      toggleOld.hidden = !stale;
      if (!stale && !old.hidden) showOld(false);
      hide.hidden = !known || stale || !items.length;
      const showInline = !hide.hidden && !state.hidden;
      for (const control of controls) control.hidden = !showInline;
      const label = state.hidden ? 'Show review' : 'Hide review';
      if (hide.textContent !== label) hide.textContent = label;
      let other = 0;
      // Inserting after the same row reverses order, so place later findings first.
      for (const x of [...items].reverse()) {
        if (!showInline || (state.filter && state.filter !== x.f.severity)) {
          x.row?.remove();
          x.node.remove();
          continue;
        }
        const line = x.id && (document.getElementById(x.id)?.closest('tr') ||
          document.querySelector(`[data-line-anchor="${x.id}"]`)?.closest('tr'));
        if (!line || !line.getClientRects().length) {
          x.row?.remove();
          if (!tray.contains(x.node)) tray.prepend(x.node);
          other++;
        } else if (x.line !== line || !x.row?.isConnected || !x.row.contains(x.node)) {
          x.row?.remove();
          x.line = line;
          x.row = el('tr', 'ar-row');
          const cell = x.row.insertCell();
          cell.colSpan = Array.from(line.cells).reduce((n, cell) => n + cell.colSpan, 0);
          cell.append(x.node);
          line.after(x.row);
        }
      }
      more.hidden = !other;
      if (!other) tray.hidden = true;
      const text = `Other (${other})`;
      if (more.textContent !== text) more.textContent = text;
      // Follow the diff, not the JSON order, then visit unanchored findings in Other.
      const ordered = showInline ? [...document.querySelectorAll('.ar-row .ar-card'), ...tray.children] : [];
      if (ordered.length !== nodes.length || ordered.some((node, i) => node !== nodes[i])) {
        nodes = ordered;
        select(undefined);
        if (nodes.length) {
          if (!nav.isConnected) document.body.append(nav);
          onScroll();
        } else {
          nav.remove();
        }
      }
    }
    return { render, remove() {
      window.removeEventListener('scroll', onScroll);
      nav.remove();
      for (const x of items) x.row?.remove();
    }};
  }

  const CTIT = 'https://clang-tidy.com/CTIT-results/';
  async function patchHash(number, refs) {
    const key = `ctit:${number}`;
    const cached = GM_getValue(key);
    if (refs && cached?.refs === refs && Date.now() - cached.time < 120000) return cached.hash;
    const data = await request(`https://github.com/llvm/llvm-project/pull/${number}.diff`, true);
    if (!data || new TextDecoder().decode(data.slice(0, 11)) !== 'diff --git ') return;
    const hash = await sha256(data);
    if (refs) GM_setValue(key, {refs, hash, time: Date.now()});
    return hash;
  }

  function link(text, url) {
    if (!/^https:\/\/(github\.com|clang-tidy\.com)\//.test(url)) return el('span', '', text);
    const a = el('a', '', text);
    a.href = url;
    a.target = '_blank';
    a.rel = 'noopener';
    return a;
  }

  function details(label) {
    const group = el('details');
    group.append(el('summary', '', label));
    return group;
  }

  // The trigger belongs to the workflow run, not the PR or even the check name.
  const issues = new Map();
  async function runIssue(id) {
    const response = await fetch(`/clang-tidy-infra/CTIT/actions/runs/${id}`, {
      credentials: 'omit', headers: {'Turbo-Frame': 'repo-content-turbo-frame'},
      redirect: 'error', signal: AbortSignal.timeout(8000),
    });
    if (!response.ok) return;
    const doc = new DOMParser().parseFromString(await response.text(), 'text/html');
    const links = doc.querySelectorAll('.col-triggered-content a[data-hovercard-type="issue"]');
    if (links.length !== 1) return;
    return links[0].getAttribute('href')?.match(/^\/clang-tidy-infra\/CTIT\/issues\/([1-9]\d*)(?:#issuecomment-\d+)?$/)?.[1];
  }

  async function addIssue(row, run, number) {
    const parts = run.id.match(/^pr-(\d+)-(\d+)-\d+-[\w-]+$/);
    if (!parts || +parts[1] !== number) return;
    const id = parts[2];
    if (!issues.has(id)) issues.set(id, runIssue(id).catch(() => { issues.delete(id); }));
    const issue = await issues.get(id);
    if (!issue) return;
    const a = link(`CTIT issue #${issue} ↗`, `https://github.com/clang-tidy-infra/CTIT/issues/${issue}`);
    a.className = 'ar-issue';
    row.append(a);
  }

  function ctitPanel({runs, pr}, hash) {
    const status = (run, digest) => !digest || !run.patch ? 'Patch unverified'
      : run.patch === digest ? 'Patch matches' : 'Outdated';
    const matches = runs.filter(r => !r.repeat && status(r, hash) === 'Patch matches');
    const selected = matches.length ? matches : [runs[0]];
    const state = status(selected[0], hash);
    const stale = state === 'Outdated';
    const alert = !stale && selected.some(r => r.fp);
    const button = el('button', alert ? 'attention' : '');
    button.type = 'button';
    const counts = selected.map(r => r.fp).join('/');
    const warning = stale ? 'Outdated' : !matches.length ? 'Unverified'
      : selected.some(r => !r.complete) ? 'Incomplete' : selected.some(r => r.unclassified) ? 'Unclassified' : '';
    button.append('CTIT', el('span', warning ? 'ar-count-extra' : '', ` · ${counts} AI FP`));
    if (warning) button.append(` · ${warning}`);
    const arrow = document.createTextNode('');
    button.append(arrow);
    button.title = `CTIT · ${counts} AI FP` + (warning ? ` · ${warning}` : '');
    const body = el('section', alert ? 'ar-ctit attention' : 'ar-ctit');
    const meta = el('div', 'ar-run-meta');
    const headers = [];
    const revisions = [];
    function expand(open) {
      body.hidden = !open;
      arrow.data = open ? ' ▴' : ' ▾';
      button.setAttribute('aria-expanded', String(open));
      if (open) headers.splice(0).forEach((row, i) => addIssue(row, selected[i], pr));
    }
    button.onclick = () => expand(body.hidden);
    for (const [i, r] of selected.entries()) {
      const runLabel = selected.length > 1 ? `Run ${i + 1}` : '';
      const candidate = matches.length && r.complete && r.new;
      const row = el('div', 'ar-run');
      headers.push(row);
      const heading = el('b');
      if (runLabel) heading.append(`${runLabel} · `);
      heading.append(el(r.fp ? 'strong' : 'span', '', `${r.fp} AI FP`), ` · ${r.check}`);
      row.append(heading);
      const result = r.complete ? '' : r.status === 'COMPLETED' ? 'Incomplete coverage · ' : `Incomplete (${r.status}) · `;
      body.append(row, el('div', '', `${result}${r.warnings} warnings · ${r.tp} TP · ${r.unclassified} unclassified`));
      if (r.baseline) {
        const unknown = r.fp - r.new - r.existing;
        const baseline = `${r.new} new${candidate ? ' Critical candidates' : ''} · ${r.existing} existing` +
          (unknown ? ` · ${unknown} unknown` : '') + (r.comparable < r.project_count ? ' · Partial baseline' : '');
        body.append(el(candidate ? 'strong' : 'small', '', `${state} · ${baseline}`));
      } else if (!matches.length) {
        body.append(el('small', '', state));
      }
      const other = details(`Other projects · ${r.projects.filter(p => !p.examples.length).length}`);
      for (const p of r.projects) {
        if (!p.examples.length) {
          other.append(el('div', '', `${p.name} · ${p.status} · ${p.warnings} warnings`));
          continue;
        }
        const group = details(`${p.name} · ${p.examples.length} AI FP` + (p.status === 'COMPLETED' ? '' : ` · ${p.status}`));
        group.ontoggle = () => {
          if (!group.open || group.childElementCount > 1) return;
          for (const d of p.examples) {
            const item = el('article');
            item.append(link(`${d.file}:${d.line}:${d.column}`, d.url), el('div', '', d.message));
            if (r.baseline) item.append(el('strong', '', candidate && d.change === 'new' ? 'New · Critical candidate' : d.change));
            group.append(item);
          }
        };
        body.append(group);
      }
      const config = details(`${runLabel || 'Run'} details · ${r.arch} · ${r.date.slice(0, 10)}`);
      const revision = el('div');
      revisions.push(revision);
      config.append(link('Full CTIT report ↗', CTIT + r.report), revision, el('div', '', `LLVM: ${r.llvm_revision}`),
        el('div', '', `Options: ${JSON.stringify(r.config)} · Toolchain: ${JSON.stringify(r.toolchain || 'default')}`));
      config.append(el('div', '', r.baseline ? `Baseline: ${r.baseline} · ${r.comparable}/${r.project_count} projects comparable`
        : 'No baseline · New warnings unknown'));
      if (other.childElementCount > 1) config.append(other);
      meta.append(config);
    }
    const history = details(`Run history (${runs.length})`);
    for (const r of runs) {
      const row = el('div');
      row.append(link(r.id, CTIT + r.report), ` · ${r.check} · ${r.fp} AI FP · ${r.status} · ${status(r, hash)}`);
      history.append(row);
    }
    if (runs.length > 1) meta.append(history);
    body.append(meta);
    expand(false);
    return {button, body, setReview(review) {
      revisions.forEach((node, i) => { node.textContent = `Reviewed: ${status(selected[i], review?.patch_sha256)}`; });
    }};
  }

  function updateCTIT(active, number) {
    const script = document.querySelector(embeddedData);
    if (active.ctitScript !== script) {
      active.ctitScript = script;
      active.refs = null;
      try {
        const pr = JSON.parse(script.textContent).payload.pullRequestsLayoutRoute.pullRequest;
        if (+pr.number === number && pr.headSha && pr.baseSha) active.refs = `${pr.headSha}:${pr.baseSha}`;
      } catch { /* Without both refs, bypass the cache. */ }
    }
    if (active.lookup?.refs === active.refs) return;
    const lookup = active.lookup = {refs: active.refs};
    active.ctit?.button.remove();
    active.ctit?.body.remove();
    active.ctit = null;
    active.results.then(async data => {
      if (active !== page || active.lookup !== lookup || data?.pr !== number || !data.runs?.length) return;
      const hash = await patchHash(number, lookup.refs).catch(() => null);
      if (active !== page || active.lookup !== lookup) return;
      active.ctit = ctitPanel(data, hash);
      active.ctit.setReview(active.review);
      active.pair.prepend(active.ctit.button);
      active.tools.after(active.ctit.body);
      schedule();
    }).catch(() => { /* The review is independent of optional CTIT data. */ });
  }

  let page;
  function update() {
    const match = location.pathname.match(/^\/llvm\/llvm-project\/pull\/(\d+)(?:\/(files|changes)\/?$|\/|$)/);
    const number = Number(match?.[1]);
    const path = location.pathname + location.search;
    if (page?.path !== path) {
      page?.overlay?.remove();
      page?.panel?.remove();
      page = { path };
      if (!number) return;
      const active = page;
      active.panel = el('div', match[2] ? 'ar-panel ar-files' : 'ar-panel');
      active.tools = el('div', 'ar-tools');
      active.pair = el('div', 'ar-pair');
      active.tools.append(active.pair);
      active.panel.append(active.tools);
      active.results = request(`${CTIT}api/pr/${number}.json`).catch(() => null);
      loadReview(number).then(async review => {
        if (!review) return;
        const ids = match[2] && await Promise.all((review.findings || []).map(anchor));
        if (active !== page) return;
        page.review = review;
        active.pair.append(button(review));
        active.ctit?.setReview(review);
        if (ids) page.overlay = overlay(review, ids, active.panel, active.tools);
        schedule();
      }).catch(() => {
        if (active !== page) return;
        const retry = el('button', '', 'Retry review');
        retry.type = 'button';
        retry.onclick = () => { active.path = null; schedule(); };
        active.tools.append(el('span', '', 'Could not load review'), retry);
        schedule();
      });
    }
    if (!number) return;
    updateCTIT(page, number);
    if (page.tools.textContent) mount(page.panel, titleElement());
    else page.panel.remove();
    page.overlay?.render();
  }

  // GitHub navigates client-side and re-renders the header, so re-check
  // whenever the DOM changes (at most once per frame) or the URL changes.
  let scheduled = false;
  function schedule() {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(() => { scheduled = false; update(); });
  }
  new MutationObserver(changes => {
    if (changes.every(c => c.type === 'attributes' && c.target.closest('.ar-panel'))) return;
    if (page?.script && changes.some(change => change.target === page.script)) page.script = null;
    if (page?.ctitScript && changes.some(change => change.target === page.ctitScript)) page.ctitScript = null;
    schedule();
  }).observe(document.documentElement,
    { childList: true, subtree: true, attributes: true,
      attributeFilter: ['open', 'aria-expanded', 'src', 'data-line-anchor', 'hidden', 'class'] });
  window.navigation?.addEventListener('currententrychange', schedule);
  for (const ev of ['turbo:load', 'popstate', 'pjax:end']) {
    window.addEventListener(ev, schedule);
    document.addEventListener(ev, schedule);
  }
  schedule();
})();
