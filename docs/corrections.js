/* Headword corrections for the glossary pages (hand-written; not generated).

   Each book has a file docs/<book>/corrections.json in the repository:

     {"corrections":[
     {"id":123,"n":0,"old":{"deva":"…"},"deva":"…","note":"","by":"login","date":"2026-11-29"}
     ]}

   id = entry, n = which headword of the entry (0 except in multi-headword entries), old = the reading before
   any correction.  A record whose reading equals `old` confirms the reading as checked by hand.
   The page applies the file on load.  An editor with write access to the repository saves a correction from
   the page itself: the page commits the changed file to `main` through the GitHub API, using an access token
   that stays in the editor's browser.  apply_corrections.py (repo root) writes the same corrections into data/.

   The page calls Corrections.init({path, label, iast, get, apply, refresh, valid, deva2iast}).
*/
(function(){
'use strict';
const REPO = 'sushrutaproject/glossaries', BRANCH = 'main', API = 'https://api.github.com';
const KEY = 'glossaries-github-token';
let cfg = null, list = [], login = '';

const store = {
  get(){ try{ return sessionStorage.getItem(KEY) || localStorage.getItem(KEY) || ''; }catch(_){ return ''; } },
  set(t, keep){ try{ sessionStorage.removeItem(KEY); localStorage.removeItem(KEY); (keep ? localStorage : sessionStorage).setItem(KEY, t); }catch(_){} },
  clear(){ try{ sessionStorage.removeItem(KEY); localStorage.removeItem(KEY); }catch(_){} login = ''; }
};
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const b64enc = s => { const b = new TextEncoder().encode(s); let o = '';
  for(let i = 0; i < b.length; i += 0x8000) o += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000)); return btoa(o); };
const b64dec = s => new TextDecoder().decode(Uint8Array.from(atob(s.replace(/\s/g, '')), c => c.charCodeAt(0)));
const serialise = recs => '{"corrections":[\n' + recs.map(r => JSON.stringify(r)).join(',\n') + '\n]}\n';
const parse = text => { const d = JSON.parse(text); return Array.isArray(d.corrections) ? d.corrections : []; };

class GitHubError extends Error { constructor(status, msg){ super(msg); this.status = status; } }
async function gh(token, method, url, body){
  const r = await fetch(API + url, {method, cache: 'no-store',
    headers: {'Accept': 'application/vnd.github+json', 'Authorization': 'Bearer ' + token, 'X-GitHub-Api-Version': '2022-11-28'},
    body: body ? JSON.stringify(body) : undefined});
  if(!r.ok){ let m = ''; try{ m = (await r.json()).message || ''; }catch(_){} throw new GitHubError(r.status, m); }
  return r.json();
}
// the corrections file as it now stands on GitHub: {recs, sha} (sha null if the file does not exist yet)
async function remote(token){
  let f;
  try{ f = await gh(token, 'GET', `/repos/${REPO}/contents/${cfg.path}?ref=${BRANCH}`); }
  catch(e){ if(e.status === 404) return {recs: [], sha: null}; throw e; }
  let content = f.content;
  if(!content) content = (await gh(token, 'GET', `/repos/${REPO}/git/blobs/${f.sha}`)).content;   // files over 1 MB
  return {recs: parse(b64dec(content)), sha: f.sha};
}
function explain(e){
  if(!(e instanceof GitHubError)) return 'Could not reach GitHub (' + esc(e.message) + '). Nothing was saved.';
  if(e.status === 401){ store.clear(); return 'GitHub did not accept the access token. Paste a valid one and try again.'; }
  if(e.status === 403 || e.status === 404)
    return 'This token may not write to ' + REPO + '. It needs “Contents: Read and write” on that repository (or the “public_repo” scope for a classic token), and your account needs write access.';
  return 'GitHub answered ' + e.status + (e.message ? ': ' + esc(e.message) : '') + '. Nothing was saved.';
}

async function load(){
  const token = store.get();
  let recs = null;
  if(token){ try{ recs = (await remote(token)).recs; }catch(_){} }              // an editor sees the newest file
  if(!recs){ try{ const r = await fetch('corrections.json?' + Date.now(), {cache: 'no-store'}); if(r.ok) recs = parse(await r.text()); }catch(_){} }
  if(recs && recs.length){ list = recs; cfg.apply(list); cfg.refresh(); }
}

async function save(rec, token){
  for(let attempt = 0; ; attempt++){
    const {recs, sha} = await remote(token);
    const i = recs.findIndex(r => r.id === rec.id && (r.n || 0) === rec.n);
    if(i >= 0){ rec.old = recs[i].old || rec.old; recs.splice(i, 1); }
    recs.push(rec);
    recs.sort((a, b) => a.id - b.id || (a.n || 0) - (b.n || 0));
    const was = rec.old.deva, now = rec.deva;
    const what = was === now && (rec.iast === undefined || rec.iast === rec.old.iast) ? `confirm ${now}`
      : was === now ? `${now}: ${rec.old.iast} → ${rec.iast}` : `${was} → ${now}`;
    try{
      const res = await gh(token, 'PUT', `/repos/${REPO}/contents/${cfg.path}`, Object.assign(
        {message: `${cfg.label} ${rec.id}: ${what}\n\nHeadword correction made on the web page by ${rec.by}.`, content: b64enc(serialise(recs)), branch: BRANCH},
        sha ? {sha} : {}));
      return {recs, commit: res.commit};
    }catch(e){ if(e.status === 409 && attempt < 3) continue; throw e; }       // someone else saved meanwhile: read again
  }
}

// ---------- the form ----------
const box = () => document.getElementById('fixbox');
function close(){ const b = box(); if(b) b.innerHTML = ''; }
function open(id, n){
  const b = box(); if(!b) return;
  const cur = cfg.get(id, n), token = store.get();
  const rec = list.find(r => r.id === id && (r.n || 0) === n);
  b.innerHTML = `<form class="fixform" autocomplete="off">
    <div class="fixrow"><label>Devanāgarī <input name="deva" lang="sa" value="${esc(cur.deva)}" spellcheck="false"></label>
      ${cfg.iast ? `<label>IAST <input name="iast" value="${esc(cur.iast)}" spellcheck="false"></label>
        <button type="button" class="btn" data-act="translit" title="Transliterate the Devanāgarī">↻ from Devanāgarī</button>`
        : `<span class="fixiast"></span>`}</div>
    <div class="fixrow"><label class="wide">Note (optional) <input name="note" maxlength="200" value="${esc(rec && rec.note || '')}"></label></div>
    ${token ? '' : `<div class="fixrow"><label class="wide">GitHub access token <input name="token" type="password" autocomplete="off" spellcheck="false"></label>
      <label class="check"><input name="keep" type="checkbox" checked> remember in this browser</label></div>
      <div class="fixhelp">Saving commits the correction to <a href="https://github.com/${REPO}" target="_blank" rel="noopener">${REPO}</a>, so it needs
      a GitHub account with write access to that repository, and an access token, made once:
      <ol><li>Open <a href="https://github.com/settings/personal-access-tokens/new" target="_blank" rel="noopener">New fine-grained token</a> at GitHub
        and set <b>Resource owner</b> to <b>${REPO.split('/')[0]}</b> (not your own account).</li>
      <li>Under <b>Repository access</b> choose <b>Only select repositories</b> and pick <b>${REPO.split('/')[1]}</b>.
        Until this is done, the permission in step 3 is not offered.</li>
      <li>Under <b>Permissions</b>, add the repository permission <b>Contents</b> and set it to <b>Read and write</b>.</li></ol>
      Generate the token and paste it above. It is kept in this browser only and sent only to github.com. When it expires
      (after 30 days, unless you chose otherwise) this box comes back and you paste a new one.
      If ${REPO.split('/')[0]} is not offered as resource owner, a <a href="https://github.com/settings/tokens/new" target="_blank" rel="noopener">classic token</a>
      with only <b>public_repo</b> ticked also works.</div>`}
    <div class="fixrow"><button type="submit" class="btn primary">Save</button>
      <button type="button" class="btn" data-act="cancel">Cancel</button>
      ${token ? `<span class="fixhelp">Saves to GitHub with the token kept in this browser. <a href="#" data-act="forget">Forget the token</a></span>` : ''}</div>
    <div class="fixmsg" role="status"></div></form>`;
  const f = b.querySelector('form'), msg = f.querySelector('.fixmsg'), submit = f.querySelector('[type=submit]');
  const changed = () => f.deva.value.normalize('NFC').trim() !== cur.orig.deva || (cfg.iast && f.iast.value.normalize('NFC').trim() !== cur.orig.iast);
  const label = () => { submit.textContent = changed() ? 'Save correction' : 'Confirm this reading';
    const s = f.querySelector('.fixiast'); if(s) s.textContent = cfg.deva2iast(f.deva.value.normalize('NFC').trim()); };
  f.addEventListener('input', label); label();
  f.addEventListener('click', ev => { const a = ev.target.closest('[data-act]'); if(!a) return; ev.preventDefault();
    if(a.dataset.act === 'cancel') close();
    else if(a.dataset.act === 'forget'){ store.clear(); open(id, n); }
    else if(a.dataset.act === 'translit'){ f.iast.value = cfg.deva2iast(f.deva.value.normalize('NFC').trim()); label(); } });
  f.addEventListener('submit', async ev => {
    ev.preventDefault();
    const deva = f.deva.value.normalize('NFC').trim(), iast = cfg.iast ? f.iast.value.normalize('NFC').trim() : undefined;
    const bad = cfg.valid(deva, iast); if(bad){ msg.className = 'fixmsg err'; msg.textContent = bad; return; }
    const t = token || f.token.value.trim();
    if(!t){ msg.className = 'fixmsg err'; msg.textContent = 'Paste a GitHub access token first.'; return; }
    submit.disabled = true; msg.className = 'fixmsg'; msg.textContent = 'Saving to GitHub…';
    try{
      if(!login) login = (await gh(t, 'GET', '/user')).login;
      if(!token) store.set(t, f.keep.checked);
      const rec = {id, n, old: cfg.iast ? {deva: cur.orig.deva, iast: cur.orig.iast} : {deva: cur.orig.deva}, deva};
      if(cfg.iast) rec.iast = iast;
      const note = f.note.value.trim(); if(note) rec.note = note;
      rec.by = login; rec.date = new Date().toISOString().slice(0, 10);
      const out = await save(rec, t);
      list = out.recs; cfg.apply(list); cfg.refresh(id);
      const b2 = box(); if(b2) b2.innerHTML = `<div class="fixmsg ok">Saved and pushed to GitHub (<a href="${esc(out.commit.html_url)}" target="_blank" rel="noopener">commit ${esc(out.commit.sha.slice(0, 7))}</a>).
        Other readers will see it once the site has rebuilt, in a minute or two.</div>`;
    }catch(e){ submit.disabled = false; msg.className = 'fixmsg err'; msg.innerHTML = explain(e);
      if(e.status === 401) setTimeout(() => open(id, n), 2500); }
  });
  f.deva.focus();
}

// what the page writes beside a headword, and under it
const button = n => `<button type="button" class="fix" data-fix="${n}" title="Correct this headword, or confirm that it is right">✎ correct</button>`;
function note(id, n){
  const r = list.find(x => x.id === id && (x.n || 0) === n); if(!r) return '';
  const same = r.deva === r.old.deva && (r.iast === undefined || r.iast === r.old.iast);
  return `<div class="fixnote">${same ? 'Reading confirmed by hand' : 'Corrected by hand from <span lang="sa">' + esc(r.old.deva) + '</span>' +
    (r.old.iast ? ' <i>' + esc(r.old.iast) + '</i>' : '')} (${esc(r.by || '')}, ${esc(r.date || '')})${r.note ? ': ' + esc(r.note) : ''}</div>`;
}

function init(c){
  cfg = c;
  const st = document.createElement('style');
  st.textContent = `
.fix{font-family:var(--ui);font-size:12.5px;font-weight:500;vertical-align:middle;margin-left:12px;padding:3px 9px;border:1px solid var(--line);
  border-radius:999px;background:var(--panel);color:var(--muted);cursor:pointer}
.fix:hover{color:var(--accent);border-color:var(--accent)}
.fixnote{font-family:var(--ui);font-size:13px;color:var(--ok);margin:4px 0 0}
.fixform{font-family:var(--ui);font-size:13.5px;border:1px solid var(--line);border-left:3px solid var(--saffron);border-radius:6px;background:var(--panel);
  padding:12px 14px;margin:10px 0 14px;max-width:760px}
.fixrow{display:flex;flex-wrap:wrap;gap:10px;align-items:flex-end;margin-bottom:10px}
.fixrow:last-of-type{align-items:center}
.fixform label{display:flex;flex-direction:column;gap:3px;font-size:12px;color:var(--muted);flex:1;min-width:180px}
.fixform label.wide{flex:2;min-width:240px}
.fixform label.check{flex:none;min-width:0;flex-direction:row;align-items:center;gap:6px;padding-bottom:9px}
.fixform input:not([type=checkbox]){font-size:17px;width:100%}
.fixform input[name=note],.fixform input[name=token]{font-family:var(--ui);font-size:14px}
.fixform input:focus{outline:2px solid var(--saffron);outline-offset:1px}
.fixiast{font-family:var(--font);font-style:italic;font-size:19px;color:var(--accent);padding-bottom:6px;flex:1}
.fixhelp{font-size:12.5px;color:var(--muted);line-height:1.45;margin-bottom:10px;max-width:60em}
.fixrow .fixhelp{margin:0}
.fixhelp ol{margin:6px 0;padding-left:22px}
.fixhelp li{margin-bottom:3px}
.fixhelp a,.fixmsg a{color:var(--accent)}
.fixform .btn.primary{background:var(--navy);color:#fff;border-color:var(--navy)}
.fixform .btn:disabled{opacity:.55;cursor:default}
.fixmsg{font-family:var(--ui);font-size:13.5px;color:var(--muted)}
.fixmsg.err{color:var(--chk)}
.fixmsg.ok{color:var(--ok);margin:8px 0 14px}`;
  document.head.appendChild(st);
  document.addEventListener('click', ev => { const b = ev.target.closest('.fix[data-fix]'); if(b) open(cfg.current(), +b.dataset.fix); });
  load();
}

window.Corrections = {init, button, note, count: () => list.length};
})();
