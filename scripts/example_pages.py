"""Publish editable worked examples from the same models used by the browser."""
from html import escape
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit


def fill_fields(page, fields):
    for field, value in fields.items():
        ident = re.escape(field)
        textarea = re.compile(r'(<textarea\b[^>]*\bid="' + ident + r'"[^>]*>).*?(</textarea>)', re.S)
        if textarea.search(page):
            page = textarea.sub(lambda m: m[1] + escape(str(value)) + m[2], page)
            continue
        control = re.compile(r'<input\b[^>]*\bid="' + ident + r'"[^>]*>')
        if not control.search(page):
            raise ValueError(f'Example input is missing: {field}')
        def replace(match):
            tag = re.sub(r'\svalue="[^"]*"', '', match[0])
            return tag[:-1] + ' value="' + escape(str(value), quote=True) + '">'
        page = control.sub(replace, page)
    return page


def links(items):
    return ''.join(f'<li><a href="{escape(item["url"], quote=True)}">{escape(item["title"])}</a></li>' for item in items)


def guide(example, tool, all_examples):
    heading = ''.join(f'<th scope="col">{escape(str(c))}</th>' for c in example['columns'])
    rows = ''.join('<tr>' + ''.join(f'<td>{escape(str(v))}</td>' for v in row) + '</tr>' for row in example['rows'])
    details = ''.join(f'<p>{escape(p)}</p>' for p in example['notes'])
    steps = ''.join(f'<li>{escape(p)}</li>' for p in example['steps'])
    others = [{'title': e['title'], 'url': '../' + e['slug'] + '/'} for e in all_examples if e['slug'] != example['slug']]
    return (
        '<section class="example-guide" id="worked-example" aria-labelledby="worked-title">'
        f'<p class="example-kicker">Worked example · {escape(tool["title"])}</p>'
        '<h2 id="worked-title">What this example shows</h2>'
        f'<p><strong>{escape(example["summary"])}</strong></p>'
        f'<p>{escape(example["evidence"])}</p><div class="example-table" tabindex="0" role="region" aria-label="Worked result">'
        f'<table><thead><tr>{heading}</tr></thead><tbody>{rows}</tbody></table></div>'
        f'{details}<h3>Try it with your own input</h3><ol>{steps}</ol>'
        f'<p><a class="example-action" href="#{escape(example["anchor"])}">Edit the prefilled example</a> · '
        '<a href="../">Open the main tool</a></p>'
        '<h3>Sources and related tools</h3><ul class="example-links">'
        + links(example['sources'] + example['related']) + '</ul>'
        + ('<h3>Another worked example</h3><ul class="example-links">' + links(others) + '</ul>' if others else '')
        + '</section>'
    )



def social_metadata(page, title, description, url):
    tags = ''.join('<meta property="' + key + '" content="' + escape(value, quote=True) + '">' for key, value in [
        ('og:type', 'website'), ('og:site_name', 'CoolCode'), ('og:title', title),
        ('og:description', description), ('og:url', url)])
    return page.replace('</head>', tags + '<meta name="twitter:card" content="summary"></head>', 1)


def publish_examples(stage, root, tool):
    result = subprocess.run(['node', str(Path(__file__).with_name('example_data.mjs')), str(root)],
                            capture_output=True, text=True, check=True, timeout=30)
    examples = json.loads(result.stdout)
    if not examples or len({e['slug'] for e in examples}) != len(examples):
        raise ValueError('Worked examples need unique slugs')
    for example in examples:
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', example['slug']):
            raise ValueError('Unsafe worked-example slug')
        if not example['rows'] or any(len(r) != len(example['columns']) for r in example['rows']):
            raise ValueError('Worked examples need a complete result table')
        for link in example['sources'] + example['related']:
            url = urlsplit(link['url'])
            if url.scheme != 'https' or not url.netloc or url.username or url.password:
                raise ValueError('Example source links must be public HTTPS URLs')
    page = (stage / 'index.html').read_text()
    if page.count('<!-- WORKED_EXAMPLES -->') != 1:
        raise ValueError('Expected one worked-example insertion point')
    shortcut_links = [{'title': e['title'], 'url': './' + e['slug'] + '/'} for e in examples]
    start = ('<section class="example-guide quick-start" aria-labelledby="quick-start-title">'
             '<h2 id="quick-start-title">Start with a worked example</h2>'
             f'<p>{escape(examples[0]["root_help"])}</p>'
             f'<p class="example-preview">{escape(examples[0]["summary"])}</p>'
             '<ul class="example-links">' + links(shortcut_links) + '</ul></section>')
    root_page = fill_fields(page.replace('<!-- WORKED_EXAMPLES -->', start), examples[0].get('root_fields', examples[0]['fields']))
    root_title = re.search(r'<title>(.*?)</title>', page, re.S)[1]
    root_page = social_metadata(root_page, root_title, tool['description'], 'https://coolcode.ca' + tool['url'])
    (stage / 'index.html').write_text(root_page)
    urls = ['https://coolcode.ca' + tool['url']]
    for example in examples:
        url = urls[0] + example['slug'] + '/'
        child = page
        # Relative assets and source links remain valid at the extra path depth.
        def deepen(match):
            value = match[2]
            if value.startswith(('#', '/', 'https:', 'http:', 'mailto:', 'tel:', 'data:')):
                return match[0]
            return match[1] + '../' + (value[2:] if value.startswith('./') else value) + match[3]
        child = re.sub(r'((?:href|src)=")([^"]+)(")', deepen, child)
        child = re.sub(r'<title>.*?</title>', lambda _: '<title>' + escape(example['title']) + ' · CoolCode</title>', child, count=1, flags=re.S)
        child = re.sub(r'<meta name="description" content="[^"]*">', lambda _: '<meta name="description" content="' + escape(example['description'], quote=True) + '">', child, count=1)
        child = re.sub(r'<link rel="canonical" href="[^"]*">', lambda _: '<link rel="canonical" href="' + url + '">', child, count=1)
        child = re.sub(r'<h1\b[^>]*>.*?</h1>', lambda _: '<h1>' + escape(example['title']) + '</h1>', child, count=1, flags=re.S)
        child = child.replace('<body', '<body class="example-route" data-example="' + example['slug'] + '" data-example-kind="' + escape(example.get('kind', ''), quote=True) + '"', 1)
        media = example['header']
        if example['slug'] == 'docx-mime-type' and example['rows'][0][0] != media:
            raise ValueError('DOCX quick answer disagrees with the reference lookup')
        snippets = [('HTTP Content-Type', 'Content-Type: ' + media)]
        if example['slug'] == 'docx-mime-type':
            snippets.insert(0, ('MIME type', media))
        answers = ''.join(
            f'<div class="snippet"><strong>{escape(label)}</strong><code>{escape(value)}</code>'
            f'<button type="button" hidden>Copy {escape(label)}</button></div>'
            for label, value in snippets)
        quick = ('<section class="quick-answer" aria-label="Copy values">' + answers
                 + '<p id="copy-status" role="status"></p><a href="#lookup">Look up another type</a>'
                 + ' · <a href="#file-section">Inspect a local file</a></section>')
        child = re.sub(r'<p class="intro">.*?</p>', lambda _: '<p class="intro">' + escape(example['intro']) + '</p>', child, count=1)
        child = child.replace('<!-- WORKED_EXAMPLES -->', quick + guide(example, tool, examples))
        child = fill_fields(child, example['fields'])
        child = social_metadata(child, example['title'], example['description'], url)
        target = stage / example['slug']
        target.mkdir()
        (target / 'index.html').write_text(child)
        urls.append(url)
    # No lastmod is invented for an unchanged illustration or source capture.
    (stage / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join('<url><loc>' + escape(u) + '</loc></url>' for u in urls) + '</urlset>\n')
