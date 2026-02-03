#!/usr/bin/env python3
"""
Filter Patent-to-Paper Citations from Reliance on Science Dataset

This script filters patent-to-paper citation data to extract citations
related to a specific set of papers (e.g., from your institution).

Data Source:
    Download pcs_oa.tsv from:
    https://relianceonscience.org/patent-to-paper-citations

Usage:
    1. Download pcs_oa.tsv from Reliance on Science
    2. Prepare your papers list (e.g., from OpenAlex output)
    3. Edit CONFIG section below
    4. Run: python filter_patent_to_paper_citations.py

Output:
    - output/filtered_patent_to_paper_citations.csv
    - output/unique_patents.csv
    - output/linkage_stats.json
"""

import pandas as pd
import json
from pathlib import Path

# ============================================================
# CONFIGURATION - Edit these parameters
# ============================================================

CONFIG = {
    # Your papers file (from OpenAlex)
    # Should have column: paper_id (OpenAlex ID without prefix, e.g., "W2741809807")
    "papers_file": "papers.csv",

    # Patent-to-paper citations file from Reliance on Science
    # Download from: https://relianceonscience.org/patent-to-paper-citations
    "citations_file": "pcs_oa.tsv",

    # Output directory
    "output_dir": "output"
}

# ============================================================


def main():
    cfg = CONFIG
    output_dir = Path(cfg['output_dir'])
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("Filter Patent-to-Paper Citations")
    print("=" * 60)

    # 1. Load your papers
    print(f"\n[1] Loading papers from {cfg['papers_file']}...")
    papers_df = pd.read_csv(cfg['papers_file'], encoding='utf-8-sig')

    # Handle different column names
    if 'paper_id' in papers_df.columns:
        paper_col = 'paper_id'
    elif 'id' in papers_df.columns:
        paper_col = 'id'
    else:
        paper_col = papers_df.columns[0]

    paper_ids = set(papers_df[paper_col].astype(str).tolist())
    print(f"    Loaded {len(paper_ids):,} unique paper IDs")

    # 2. Load patent-to-paper citations
    print(f"\n[2] Loading patent-to-paper citations from {cfg['citations_file']}...")
    # Support both TSV and CSV formats
    if cfg['citations_file'].endswith('.tsv'):
        citations_df = pd.read_csv(cfg['citations_file'], sep='\t')
    else:
        citations_df = pd.read_csv(cfg['citations_file'])
    print(f"    Total citations in dataset: {len(citations_df):,}")
    print(f"    Columns: {list(citations_df.columns)}")

    # 3. Identify paper ID column in citations file
    paper_id_col = None
    for col in ['paperid', 'paper_id', 'oaid', 'openalex_id']:
        if col in citations_df.columns:
            paper_id_col = col
            break

    if not paper_id_col:
        print("    Error: Cannot find paper ID column in citations file")
        print(f"    Available columns: {list(citations_df.columns)}")
        return

    print(f"    Using column '{paper_id_col}' for paper IDs")

    # 4. Filter citations
    print("\n[3] Filtering citations...")
    citations_df[paper_id_col] = citations_df[paper_id_col].astype(str)
    filtered_df = citations_df[citations_df[paper_id_col].isin(paper_ids)]
    print(f"    Matched citations: {len(filtered_df):,}")

    if len(filtered_df) == 0:
        print("\n    No matches found!")
        print("    Check that paper IDs match between files")
        return

    # 5. Statistics
    print("\n[4] Statistics:")
    unique_papers = filtered_df[paper_id_col].nunique()
    patent_col = 'patent' if 'patent' in filtered_df.columns else filtered_df.columns[0]
    unique_patents = filtered_df[patent_col].nunique()

    print(f"    Unique papers with patent citations: {unique_papers:,}")
    print(f"    Unique patents citing your papers: {unique_patents:,}")
    print(f"    Average patents per paper: {len(filtered_df)/unique_papers:.1f}")

    stats = {
        "total_citations": len(filtered_df),
        "unique_papers": unique_papers,
        "unique_patents": unique_patents,
        "total_source_papers": len(paper_ids),
        "paper_coverage_pct": round(unique_papers / len(paper_ids) * 100, 1)
    }

    # Score distribution if available
    for score_col in ['ppp_score', 'confscore', 'score']:
        if score_col in filtered_df.columns:
            print(f"\n    {score_col} distribution:")
            score_counts = filtered_df[score_col].value_counts().sort_index()
            for score, count in score_counts.items():
                print(f"      Score {score}: {count:,}")
            stats[score_col] = score_counts.to_dict()
            break

    # 6. Save outputs
    print(f"\n[5] Saving outputs to {output_dir}/")

    # Filtered citations
    output_file = output_dir / "filtered_patent_to_paper_citations.csv"
    filtered_df.to_csv(output_file, index=False)
    print(f"    Saved {len(filtered_df):,} citations to {output_file.name}")

    # Unique patents
    patents_file = output_dir / "unique_patents.csv"
    unique_patents_df = filtered_df[[patent_col]].drop_duplicates()
    unique_patents_df.to_csv(patents_file, index=False)
    print(f"    Saved {len(unique_patents_df):,} unique patents to {patents_file.name}")

    # Statistics
    stats_file = output_dir / "linkage_stats.json"
    with open(stats_file, 'w') as f:
        json.dump(stats, f, indent=2)
    print(f"    Saved statistics to {stats_file.name}")

    # 7. Sample output
    print("\n[6] Sample of filtered citations:")
    print(filtered_df.head(5).to_string(index=False))

    print(f"\n{'=' * 60}")
    print("Done!")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
