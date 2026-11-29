"""Browser test of the headword-correction buttons on both public pages, with GitHub mocked (nothing is committed).

    ~/.venvs/glossaries/bin/python test_corrections.py [screenshot-prefix]     (CHROMIUM=/path/to/chrome to use a browser already installed)

Serves docs/ locally, answers the api.github.com calls from memory, and checks: the button opens the form, saving
writes the right file and commit message, the page shows the corrected headword and finds it in the search, a
corrected Sabdakosa headword corrects its sub-entries, and a reload applies the saved file.
"""
import base64, functools, http.server, json, os, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
SHOT = sys.argv[1] if len(sys.argv) > 1 else ''
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=f'{ROOT}/docs'))
srv.RequestHandlerClass.log_message = lambda *a: None
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_address[1]}'
fails = []
def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what)
    if not ok: fails.append(what)


def run(pw, book, steps):
    files, puts = {}, []                                   # the mocked repository: path -> text
    def api(route):
        req, url = route.request, route.request.url
        if req.headers.get('authorization') != 'Bearer TEST-TOKEN':
            return route.fulfill(status=401, json={'message': 'Bad credentials'})
        if url.endswith('/user'): return route.fulfill(json={'login': 'tester'})
        if '/contents/' not in url: print('unexpected call', req.method, url); return route.fulfill(status=500, json={})
        path = url.split('/contents/')[1].split('?')[0]
        if req.method == 'GET':
            if path not in files: return route.fulfill(status=404, json={'message': 'Not Found'})
            return route.fulfill(json={'sha': f'sha{len(puts)}', 'content': base64.b64encode(files[path].encode()).decode()})
        body = json.loads(req.post_data)
        if path in files and body.get('sha') != f'sha{len(puts)}': return route.fulfill(status=409, json={'message': 'conflict'})
        files[path] = base64.b64decode(body['content']).decode(); puts.append(body)
        route.fulfill(json={'commit': {'sha': 'abcdef1234567', 'html_url': 'https://github.com/x/commit/abcdef1'}})
    br = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None); ctx = br.new_context(viewport={'width': 1300, 'height': 900}); pg = ctx.new_page()
    errors = []; pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.route('https://api.github.com/**', api)
    pg.route('https://iiif.archive.org/**', lambda r: r.abort())
    pg.route(f'{BASE}/{book}/corrections.json*', lambda r: r.fulfill(body=files.get(f'docs/{book}/corrections.json', '{"corrections":[]}'), content_type='application/json'))
    pg.goto(f'{BASE}/{book}/'); pg.wait_for_timeout(700)
    steps(pg, files, puts)
    check(not errors, f'{book}: no JavaScript errors {errors or ""}')
    br.close()


def sabdakosa(pg, files, puts):
    d = json.load(open(f'{ROOT}/ayurvediya-sabdakosa-1968/data/concordance.json'))
    par = next(e for e in d['entries'] if e['id'] == 7); kid = next(e for e in d['entries'] if e.get('parent') == 7)
    old, new = par['headword']['deva'], 'अंसक'
    pg.fill('#q', old); pg.wait_for_timeout(400); pg.click('.item[data-id="7"]')
    pg.click('.fix'); check(pg.input_value('.fixform [name=deva]') == old, 'Sabdakosa: form opens with the present reading')
    check(pg.inner_text('.fixform [type=submit]') == 'Confirm this reading', 'unchanged reading offers to confirm')
    pg.fill('.fixform [name=deva]', 'two words'); pg.click('.fixform [type=submit]')
    check('single word' in pg.inner_text('.fixmsg') and not puts, 'a reading that is not one Devanagari word is refused')
    pg.fill('.fixform [name=deva]', new); check(pg.inner_text('.fixiast') == 'aṃsaka', 'transliteration follows the typing')
    pg.fill('.fixform [name=token]', 'WRONG'); pg.click('.fixform [type=submit]'); pg.wait_for_timeout(400)
    check('did not accept' in pg.inner_text('.fixmsg') and not puts, 'a bad token is reported and nothing saved')
    pg.fill('.fixform [name=token]', 'TEST-TOKEN'); pg.fill('.fixform [name=note]', 'test'); pg.click('.fixform [type=submit]'); pg.wait_for_timeout(600)
    check(len(puts) == 1 and puts[0]['branch'] == 'main' and puts[0]['message'].startswith(f'Śabdakośa 7: {old} → {new}'), 'one commit to main with a clear message')
    rec = json.loads(files['docs/ayurvediya-sabdakosa-1968/corrections.json'])['corrections']
    check(rec == [{'id': 7, 'n': 0, 'old': {'deva': old}, 'deva': new, 'note': 'test', 'by': 'tester', 'date': rec[0]['date']}], f'file holds the record {rec}')
    check(new in pg.inner_text('.hw') and 'Corrected by hand from' in pg.inner_text('.fixnote') and 'Saved and pushed' in pg.inner_text('#fixbox'), 'entry shows the correction')
    if SHOT: pg.screenshot(path=SHOT + '-sabdakosa.png')
    pg.fill('#q', new + kid['member']); pg.wait_for_timeout(400)
    check(pg.locator(f'.item[data-id="{kid["id"]}"]').count() == 1, 'sub-entry is found under the corrected headword')
    pg.reload(); pg.wait_for_timeout(900)
    pg.fill('#q', new); pg.wait_for_timeout(400)
    check(pg.locator('.item[data-id="7"]').count() == 1, 'after a reload the saved correction is applied')
    pg.click('.item[data-id="7"]'); pg.click('.fix')
    check(pg.locator('.fixform [name=token]').count() == 0, 'the token is remembered')
    pg.fill('.fixform [name=deva]', old); pg.click('.fixform [type=submit]'); pg.wait_for_timeout(600)
    rec = json.loads(files['docs/ayurvediya-sabdakosa-1968/corrections.json'])['corrections']
    check(len(rec) == 1 and rec[0]['deva'] == old and rec[0]['old'] == {'deva': old} and 'confirm' in puts[-1]['message'], 'a second save replaces the record and keeps the first reading as "old"')


def singh(pg, files, puts):
    pg.fill('#q', 'aksa'); pg.wait_for_timeout(400); pg.click('.item[data-id="5"]')
    check(pg.locator('#view .fix').count() == 2, 'Singh & Chunekar: one button for each headword of the entry')
    pg.locator('#view .fix').nth(1).click()
    check(pg.input_value('.fixform [name=iast]') == 'akṣaka', 'form opens on the second headword')
    pg.fill('.fixform [name=deva]', 'अक्षिक'); pg.click('[data-act=translit]')
    check(pg.input_value('.fixform [name=iast]') == 'akṣika', 'IAST can be taken from the Devanagari')
    pg.fill('.fixform [name=token]', 'TEST-TOKEN'); pg.click('.fixform [type=submit]'); pg.wait_for_timeout(600)
    rec = json.loads(files['docs/singh-chunekar-1972/corrections.json'])['corrections']
    check(len(rec) == 1 and rec[0]['n'] == 1 and rec[0]['iast'] == 'akṣika' and rec[0]['old'] == {'deva': 'अक्षक', 'iast': 'akṣaka'}, f'file holds the record {rec}')
    check('akṣika' in pg.inner_text('.hw') and 'akṣa' in pg.inner_text('.hw'), 'entry shows both headwords, the second corrected')
    if SHOT: pg.screenshot(path=SHOT + '-singh.png')
    pg.fill('#q', 'aksika'); pg.wait_for_timeout(400)
    check(pg.locator('.item[data-id="5"]').count() == 1, 'search finds the corrected headword')
    pg.click('#tabs [data-m=about]'); check('1 so far' in pg.inner_text('#view'), 'About page counts the corrections')


with sync_playwright() as pw:
    run(pw, 'ayurvediya-sabdakosa-1968', sabdakosa)
    run(pw, 'singh-chunekar-1972', singh)
print('FAILED: ' + '; '.join(fails) if fails else 'all correction tests passed')
sys.exit(1 if fails else 0)
