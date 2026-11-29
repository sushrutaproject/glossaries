# Glossaries

Searchable concordances of reference works on Indian materia medica, built from public scans.

| Work | Search | Data |
|---|---|---|
| Thakur Balwant Singh & K. C. Chunekar, *Glossary of Vegetable Drugs in Bṛhattrayī* (Varanasi, 1972) | [online search](https://sushrutaproject.github.io/glossaries/singh-chunekar-1972/) | [`singh-chunekar-1972/`](singh-chunekar-1972/) |
| Veṇīmādhavaśāstrī Jośī & Nārāyaṇa Harī Jośī, *Āyurvedīya Śabdakośa*, vol. 1 (Mumbaī, 1968) | [online search](https://sushrutaproject.github.io/glossaries/ayurvediya-sabdakosa-1968/) | [`ayurvediya-sabdakosa-1968/`](ayurvediya-sabdakosa-1968/) |

Each glossary folder has its own README describing what the data contains, how it was made and how reliable it is.

## Corrections

Each search page has a **✎ correct** button beside every headword. Editors with write access to this repository can correct a
reading there; the page commits it to `docs/<work>/corrections.json`. Run `python3 apply_corrections.py` to write the
corrections into the data files as well. Other readers: please open an issue.

## Licences

- Code (`*/pipeline/`, `docs/`): [MIT](LICENSE)
- Concordance data (`*/data/`): [CC BY 4.0](LICENSE-DATA), for our own contribution (OCR, reconciliation and parsing).
  The scholarship belongs to the original authors: cite their book.

The books themselves are not reproduced here. Where they are in copyright, or their status is not established, the repository holds index data only
(headwords, gender, page numbers, botanical names, citations), and the search pages show the original page images live from
the Internet Archive via IIIF.
