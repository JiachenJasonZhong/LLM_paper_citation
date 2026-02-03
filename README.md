# Paper-Patent Citation Data Download Scripts

Scripts for downloading scholarly paper and patent data from public APIs.

## Data Sources

| Source | Data Type | API |
|--------|-----------|-----|
| OpenAlex | Papers, Authors, Concepts, Citations | https://docs.openalex.org/ |
| PatentsView | Patents, Inventors, Assignees | https://patentsview.org/ |
| Reliance on Science | Patent-to-Paper Citations | https://relianceonscience.org/ |

## Folder Structure

```
code_share_paper_citation_download/
├── 1_openalex_papers/
│   ├── fetch_openalex_data.py      # OpenAlex API library
│   └── fetch_institution_papers.py # Fetch papers by institution
├── 2_reliance_on_science_linkage/
│   └── filter_patent_to_paper_citations.py  # Filter patent-to-paper citations
└── 3_patentsview_patents/
    ├── fetch_patentsview_data.py   # PatentsView API library
    └── fetch_patents_by_id.py      # Fetch patents by ID list
```

## Usage

### Step 1: OpenAlex - Fetch Papers

```bash
cd 1_openalex_papers
python fetch_institution_papers.py
```

**Configuration** (edit `fetch_institution_papers.py`):
- `INSTITUTION_ID`: OpenAlex institution ID (e.g., "I111979921" for Northwestern)
- `START_YEAR` / `END_YEAR`: Publication year range
- `EMAIL`: Your email for API polite pool

**Output**: `output/works_2000_2020.csv` (and authors, references, concepts, etc.)

### Step 2: Reliance on Science - Filter Linkages

Download `pcs_oa.tsv` from https://relianceonscience.org/patent-to-paper-citations

```bash
cd 2_reliance_on_science_linkage
# Copy your papers file
cp ../1_openalex_papers/output/works_2000_2020.csv papers.csv
python filter_patent_to_paper_citations.py
```

**Output**:
- `output/filtered_patent_to_paper_citations.csv` - All patent-paper citation links
- `output/unique_patents.csv` - Patent IDs for next step

### Step 3: PatentsView - Fetch Patent Metadata

```bash
cd 3_patentsview_patents
# Copy patent IDs from previous step
cp ../2_reliance_on_science_linkage/output/unique_patents.csv patent_ids.csv
python fetch_patents_by_id.py
```

**Prerequisites**:
- Get API key from https://patentsview.org/apis/keyrequest
- Edit `fetch_patents_by_id.py` and set your API key

**Output**: `output/patents_metadata.csv`, `output/inventors.csv`

**Note**: PatentsView only supports US granted patents. Non-US patents (WO, EP, CN, etc.) and US applications will be skipped.

## Requirements

```bash
pip install requests pandas
```

## Data Schema

### OpenAlex Papers
| Field | Description |
|-------|-------------|
| paper_id | OpenAlex work ID |
| doi | Digital Object Identifier |
| title | Paper title |
| publication_year | Year published |
| cited_by_count | Citation count |
| abstract_text | Abstract |

### PatentsView Patents
| Field | Description |
|-------|-------------|
| patent_id | Patent number |
| title | Patent title |
| patent_type | utility/design/plant |
| patent_date | Grant date |
| patent_abstract | Abstract |
| assignee | Assignee organization |
| cpc_codes | CPC classification |

## Notes

- OpenAlex: No API key required, but providing email enables polite pool (10x faster rate limits)
- PatentsView: API key required, rate limit 45 requests/min
- Reliance on Science: Download `pcs_oa.tsv` manually (requires registration)
