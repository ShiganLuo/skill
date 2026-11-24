# Europe PMC full-text extraction (curl, no web tools)

Route for pulling open-access paper full text when `web_search` /
`web_extract` are unavailable: publisher sites (Cell Press, Genome Research,
Nature) block or paywall `curl`, but Europe PMC mirrors the OA copy for most
methods-heavy papers.

## 1. Resolve DOI or title → PMCID

```bash
curl -sG "https://www.ebi.ac.uk/europepmc/webservices/rest/search" \
  --data-urlencode 'query=DOI:"10.1101/gr.279095.124"' \
  --data-urlencode 'format=json' --data-urlencode 'resultType=core' \
  -o search.json
# TITLE:"..." also works for un-DOI'd papers. Read: pmid, pmcid, isOpenAccess,
# inEPMC, abstractText. Full text needs inEPMC=Y / isOpenAccess=Y.
```

## 2. Fetch JATS XML full text

```bash
curl -s "https://www.ebi.ac.uk/europepmc/webservices/rest/PMC11610455/fullTextXML" \
  -o PMC11610455.xml
```

## 3. Extract sections by title keyword

Parse with `xml.etree.ElementTree`; iterate `sec`/`title`, dump direct `p`
children per matching section:

```python
from xml.etree import ElementTree as ET
root = ET.parse("PMC11610455.xml").getroot()
for sec in root.iter('sec'):
    title = sec.find('title')
    if title is None:
        continue
    t = ''.join(title.itertext()).strip()
    if any(w.lower() in t.lower() for w in wanted):   # e.g. ['Methods','footprint']
        for p in sec:
            if p.tag == 'p':
                print(''.join(p.itertext()).strip())
```

To list all section titles first (cheap way to learn a paper's analysis set),
walk `root.iter('sec')` and print each `title` — STAR Methods sub-section names
read like an analysis inventory ("Motif analysis", "Haplotyping", "Co-actuation").

## Pitfalls

- **Grepping raw XML for prose.** Inline tags split sentences, so keyword hits
  are fragments; strip to text with `itertext()` before searching or quoting.
- **Piping `curl` into `python3 -c`.** Save the response to a scratch file
  first, then parse — the exact bytes stay reviewable and security scanners
  stop flagging the pipeline.
- **Giving up on a paywalled DOI.** Europe PMC holds the OA manuscript even
  when the publisher page is walled; only fall back to bioRxiv preprints (its
  API) when `inEPMC` is false.
- **Nested sections double-dumping.** `sec` elements nest; `root.iter` hits
  every level — match on exact/keyword titles and print only direct `p`
  children to avoid re-printing sub-section text under the parent.
