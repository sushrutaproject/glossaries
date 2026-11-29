"""Put the public page's data into the current template.html, without re-running the pipeline.

    python3 retemplate.py PAGE.html        e.g. ../../docs/singh-chunekar-1972/index.html

For a change to template.html alone.  The data block of the existing public page is kept exactly as it is, so the
result is what make_public.py would write (make_public.py needs the private OCR in work/ and out/).
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SUBTITLE = 'concordance of headwords, botanical names and Saṃhitā citations, with page images from the Internet Archive'
page = sys.argv[1]
blob = re.search(r'<script id="data" type="application/json">(.*?)</script>', open(page, encoding='utf-8').read(), re.S).group(1)
assert '"public":true' in blob[:40], 'not a public page'
html = open(f'{HERE}/template.html', encoding='utf-8').read()
html = html.replace('__DATA__', blob).replace('__PDF__', '').replace('__SUBTITLE__', SUBTITLE)
out = sys.argv[2] if len(sys.argv) > 2 else page
open(out, 'w', encoding='utf-8').write(html)
print('page', out, len(html), 'bytes')
