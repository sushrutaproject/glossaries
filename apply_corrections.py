"""Write the headword corrections made on the web pages into the public data files.

    python3 apply_corrections.py [repo_root]        (use ~/.venvs/glossaries/bin/python: needs indic_transliteration)

The search pages apply docs/<book>/corrections.json themselves when they load (docs/corrections.js), so a correction
saved from a page is visible at once.  This script brings <book>/data/concordance.json, entries.csv and citations.csv
into line with them.  Run it after `git pull` whenever corrections have been made, and again after any rebuild of the
data (a rebuild writes the uncorrected readings).  It changes nothing when there is nothing new to apply.

A correction: {"id": entry, "n": headword number within the entry, "old": reading before, "deva": …, "iast": …}.
A corrected or confirmed headword gets status "ok".  In the Sabdakosa it also gets "read": "hand", and a corrected
headword corrects the full forms of its sub-entries, which begin with it.
"""
import csv, json, os, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
RANK = {'ok': 0, 'probable': 1, 'check': 2}


def corrections(book):
    path = f'{ROOT}/docs/{book}/corrections.json'
    return json.load(open(path, encoding='utf-8'))['corrections'] if os.path.exists(path) else []


def write_if_changed(path, text):
    if open(path, encoding='utf-8', newline='').read() == text: return False
    open(path, 'w', encoding='utf-8', newline='').write(text)
    return True


def patch_csv(path, key, values):
    """Set columns of the rows whose column `key` is in `values` ({id: {column: value}})."""
    rows = list(csv.reader(open(path, encoding='utf-8', newline='')))
    head = rows[0]
    for row in rows[1:]:
        for col, v in values.get(int(row[head.index(key)]), {}).items():
            row[head.index(col)] = v
    import io
    out = io.StringIO(); csv.writer(out).writerows(rows)
    return write_if_changed(path, out.getvalue())


def sabdakosa():
    book, recs = 'ayurvediya-sabdakosa-1968', corrections('ayurvediya-sabdakosa-1968')
    if not recs: return print(f'{book}: no corrections')
    from indic_transliteration import sanscript
    iast = lambda s: sanscript.transliterate(s, sanscript.DEVANAGARI, sanscript.IAST)
    path = f'{ROOT}/{book}/data/concordance.json'
    d = json.load(open(path, encoding='utf-8'))
    by = {e['id']: e for e in d['entries']}
    touched, skipped = set(), 0
    for c in recs:
        e = by.get(c['id'])
        if not e: skipped += 1; continue
        h, old = e['headword'], e['headword']['deva']
        h.update(deva=c['deva'], iast=iast(c['deva']), status='ok', read='hand'); touched.add(e['id'])
        if old == c['deva']: continue
        for k in d['entries']:                                   # the sub-entries, unless corrected themselves
            if k.get('parent') == e['id'] and k['headword'].get('read') != 'hand' and k['headword']['deva'].startswith(old):
                k['headword']['deva'] = c['deva'] + k['headword']['deva'][len(old):]
                k['headword']['iast'] = iast(k['headword']['deva']); touched.add(k['id'])
    for c in recs:                                               # a sub-entry's own correction wins over its parent's
        if c['id'] in by: by[c['id']]['headword'].update(deva=c['deva'], iast=iast(c['deva']))
    changed = write_if_changed(path, json.dumps(d, ensure_ascii=False, separators=(',', ':')))
    vals = {i: {'headword_iast': by[i]['headword']['iast'], 'headword_deva': by[i]['headword']['deva'],
                'status': by[i]['headword']['status']} for i in touched}
    changed |= patch_csv(f'{ROOT}/{book}/data/entries.csv', 'id', vals)
    changed |= patch_csv(f'{ROOT}/{book}/data/citations.csv', 'entry_id', {i: {'headword_iast': v['headword_iast']} for i, v in vals.items()})
    print(f'{book}: {len(recs)} corrections, {len(touched)} entries affected' + (f', {skipped} skipped (no such entry)' if skipped else '')
          + ('' if changed else '; data already up to date'))


def singh_chunekar():
    book, recs = 'singh-chunekar-1972', corrections('singh-chunekar-1972')
    if not recs: return print(f'{book}: no corrections')
    path = f'{ROOT}/{book}/data/concordance.json'
    d = json.load(open(path, encoding='utf-8'))
    by = {e['id']: e for e in d['entries']}
    touched, skipped = set(), 0
    for c in recs:
        e = by.get(c['id']); n = c.get('n', 0)
        if not e or n >= len(e['headwords']): skipped += 1; continue
        e['headwords'][n].update(deva=c['deva'], iast=c.get('iast') or e['headwords'][n]['iast'], status='ok')
        e['status'] = max((h['status'] for h in e['headwords']), key=RANK.get); touched.add(e['id'])
    changed = write_if_changed(path, json.dumps(d, ensure_ascii=False, indent=1))
    join = lambda e, f: ' / '.join(h[f] for h in e['headwords'])
    vals = {i: {'headword_iast': join(by[i], 'iast'), 'headword_deva': join(by[i], 'deva'), 'ocr_status': by[i]['status']} for i in touched}
    changed |= patch_csv(f'{ROOT}/{book}/data/entries.csv', 'id', vals)
    changed |= patch_csv(f'{ROOT}/{book}/data/citations.csv', 'entry_id', {i: {'headword_iast': v['headword_iast']} for i, v in vals.items()})
    print(f'{book}: {len(recs)} corrections, {len(touched)} entries affected' + (f', {skipped} skipped (no such headword)' if skipped else '')
          + ('' if changed else '; data already up to date'))


if __name__ == '__main__':
    singh_chunekar()
    sabdakosa()
