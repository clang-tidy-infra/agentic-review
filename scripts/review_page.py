"""Render a v2 review, retaining the narrative sections only available in Markdown."""

from html import escape
from urllib.parse import quote

from markdown_it import MarkdownIt


SECTIONS = {
    'reasoning': 'Why this happens',
    'reproducer': 'Reproducer',
    'suggested_fix': 'Suggested fix',
    'verification': 'Verification',
    'references': 'References',
}

STYLE = """
<style>
.review { --border: #d0d7de; --surface: #f6f8fa; --muted: #57606a; overflow-wrap: anywhere; }
.review h1 { font-size: 24px; line-height: 1.35; }
.review h2 { font-size: 20px; }
.review summary { cursor: pointer; }
.tools, .actions { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.tools { margin: 24px 0 12px; }
.tools select { margin-right: auto; }
.review button, .review select { font: inherit; font-size: 13px; font-weight: 600;
  background: var(--surface); color: inherit; border: 1px solid var(--border);
  border-radius: 6px; padding: 6px 10px; cursor: pointer; }
.review button:hover, .review select:hover { border-color: var(--muted); }
.review [hidden] { display: none; }
.finding { --accent: #0969da; border: 1px solid var(--border); border-left: 4px solid var(--accent);
  border-radius: 8px; margin-bottom: 14px; scroll-margin-top: 16px; }
.critical { --accent: #cf222e; }
.suggestion { --accent: #9a6700; }
.finding:target { outline: 2px solid var(--accent); outline-offset: 2px; }
.finding > summary { background: var(--surface); border-radius: 5px; padding: 10px 14px;
  font-size: 14px; color: var(--muted); }
.finding > summary b { color: var(--accent); }
.finding > summary a { margin-left: 10px; }
.finding > summary .permalink { float: right; font-variant-numeric: tabular-nums; }
.comment { padding: 0 16px; }
.actions { padding: 0 16px 12px; font-size: 14px; }
.actions button { margin-left: auto; }
.actions textarea { width: 100%; }
.evidence { flex: 1; min-width: 0; }
.evidence[open] { flex-basis: 100%; }
.evidence summary { color: var(--muted); font-weight: 600; width: fit-content; }
.evidence h4 { margin: 14px 0 4px; }
.evidence p, .evidence pre { margin: 4px 0 8px; }
@media (prefers-color-scheme: dark) {
  .review { --border: #3d444d; --surface: #161b22; --muted: #b1bac4; }
  .critical { --accent: #ff938a; }
  .suggestion { --accent: #ffdf8b; }
  .nit { --accent: #79c0ff; }
}
</style>
"""

CONTROLS = r"""
<script type="module">
const cards = [...document.querySelectorAll('.finding')];
const filter = document.querySelector('.tools select');
document.querySelector('.tools').hidden = false;
filter.onchange = () => {
  for (const card of cards) card.hidden = !!filter.value && !card.classList.contains(filter.value);
};
for (const button of document.querySelectorAll('.tools button')) {
  button.onclick = () => {
    for (const card of cards) if (!card.hidden) card.open = button.dataset.action === 'expand';
  };
}
function reveal() {
  const card = document.querySelector('.finding:target');
  if (!card) return;
  if (card.hidden) {
    filter.value = '';
    filter.onchange();
  }
  card.open = true;
  card.scrollIntoView();
}
window.addEventListener('hashchange', reveal);
reveal();
for (const card of cards) {
  const button = card.querySelector('button');
  button.hidden = false;
  const manual = card.querySelector('textarea');
  let reset;
  button.onclick = async () => {
    clearTimeout(reset);
    manual.hidden = true;
    try {
      await navigator.clipboard.writeText(manual.value);
      button.textContent = 'Copied';
    } catch {
      manual.hidden = false;
      manual.select();
      button.textContent = 'Copy manually';
    }
    reset = setTimeout(() => button.textContent = 'Copy comment', 3000);
  };
}
</script>
"""


def render_review(review, body, verdict_badge):
    md = MarkdownIt('commonmark', {'html': False}).enable('table')
    # Split only at real top-level headings, never at text inside examples.
    tokens = md.parse(body)
    sections = [(t.map[0], tokens[i + 1].content) for i, t in enumerate(tokens)
                if t.type == 'heading_open' and t.tag == 'h2' and t.level == 0]
    lines = body.splitlines(keepends=True)
    intro_end = sections[0][0] if sections else len(lines)
    parts = [STYLE, '<main class="review">', md.render(''.join(lines[:intro_end])),
             verdict_badge, md.render(review['summary'].removeprefix('AI-generated review\n\n'))]
    footer = []
    for i, (start, heading) in enumerate(sections):
        end = sections[i + 1][0] if i + 1 < len(sections) else len(lines)
        if heading in ('Critical issues', 'Suggestions', 'Nits', 'Summary'):
            continue
        target = parts if heading == 'Since last review' else footer
        target.append(md.render(''.join(lines[start:end])))

    findings = review['findings']
    if findings:
        parts.append('<div class="tools" hidden><select aria-label="Filter findings">'
                     f'<option value="">All findings ({len(findings)})</option>')
        for severity, label in [('critical', 'Critical'), ('suggestion', 'Suggestions'), ('nit', 'Nits')]:
            count = sum(f['severity'] == severity for f in findings)
            if count:
                parts.append(f'<option value="{severity}">{label} ({count})</option>')
        parts.append('</select><button data-action="expand">Expand all</button>'
                     '<button data-action="collapse">Collapse all</button></div>')
        for index, finding in enumerate(findings, 1):
            severity = escape(finding['severity'])
            key = 'finding-' + quote(finding['id'], safe='')
            category = escape(finding['category'])
            rules = escape(', '.join(finding['rules']))
            status = {'yes': 'verified', 'no': 'unverified', 'no (clang-query)': 'unverified (clang-query)'}
            verification = ' · ' + status[finding['verified']] if 'verified' in finding else ''
            parts.append(f'<details class="finding {severity}" id="{key}" open><summary>'
                         f'<a class="permalink" href="#{quote(key)}" title="Link to this finding">#{index}</a>'
                         f'<b>{severity.capitalize()}</b> · {category} · {rules}{verification}')
            if path := finding.get('path'):
                url = f'https://github.com/llvm/llvm-project/blob/{review["head_sha"]}/{quote(path)}'
                location = escape(path.rsplit('/', 1)[-1])
                if line := finding.get('line'):
                    start = finding.get('start_line', line)
                    url += f'#L{start}' + (f'-L{line}' if start != line else '')
                    location += f':{start}' + (f'–{line}' if start != line else '')
                parts.append(f'<a href="{url}" title="{escape(path)}">{location}</a>')
            comment = finding['comment']
            parts.append(f'</summary><div class="comment">{md.render(comment)}</div><div class="actions">')
            if details := finding.get('details'):
                parts.append('<details class="evidence"><summary>Technical details</summary>')
                for name, label in SECTIONS.items():
                    if name in details:
                        parts.append(f'<h4>{label}</h4>{md.render(details[name])}')
                parts.append('</details>')
            parts.append('<button hidden>Copy comment</button>'
                         '<textarea hidden readonly rows="5" aria-label="Copy manually">'
                         f'AI-generated review\n\n{escape(comment)}</textarea></div></details>')
        parts.append(CONTROLS)

    return ''.join(parts + footer) + '</main>'
