#!/usr/bin/env python3
"""
Fetch Patents by ID List from PatentsView API

This script fetches patent metadata for a list of patent IDs.

Usage:
    1. Prepare patent_ids.csv with columns: patent_id (e.g., "9023377")
    2. Edit CONFIG section below
    3. Run: python fetch_patents_by_id.py

Output:
    - output/patents_metadata.csv
    - output/inventors.csv
"""

import csv
import json
import time
from pathlib import Path
from datetime import datetime
from fetch_patentsview_data import PatentsViewFetcher

# ============================================================
# CONFIGURATION - Edit these parameters
# ============================================================

CONFIG = {
    # PatentsView API key (get from https://patentsview.org/apis/keyrequest)
    "api_key": "YOUR_API_KEY_HERE",

    # Input file with patent IDs
    # Should have column: patent_id (e.g., "9023377", "10131658")
    "patent_ids_file": "patent_ids.csv",

    # Output directory
    "output_dir": "output",

    # Batch size (max ~80 due to URL length limits)
    "batch_size": 80,

    # Progress checkpoint file
    "progress_file": "output/fetch_progress.json"
}

# ============================================================


def load_patent_ids(filepath: str) -> list:
    """Load patent IDs from CSV file."""
    ids = []
    with open(filepath, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Handle different column names
            pid = row.get('patent_id') or row.get('patent_number') or row.get('patent')
            if pid:
                # Clean up ID format
                pid = pid.replace('US', '').replace('us', '').replace('-', '').strip()
                # Remove suffix like B2, B1, A1
                for suffix in ['B2', 'B1', 'A1', 'A2', 'b2', 'b1', 'a1', 'a2']:
                    pid = pid.replace(suffix, '')
                if pid.isdigit():
                    ids.append(pid)
    return list(set(ids))  # Remove duplicates


def load_progress(filepath: str) -> set:
    """Load progress from checkpoint file."""
    try:
        with open(filepath, 'r') as f:
            data = json.load(f)
            return set(data.get('fetched_ids', []))
    except FileNotFoundError:
        return set()


def save_progress(filepath: str, fetched_ids: set):
    """Save progress to checkpoint file."""
    Path(filepath).parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, 'w') as f:
        json.dump({'fetched_ids': list(fetched_ids)}, f)


def main():
    cfg = CONFIG

    print("=" * 60)
    print("PatentsView Patent Fetcher by ID")
    print("=" * 60)

    # Load patent IDs
    print(f"\nLoading patent IDs from {cfg['patent_ids_file']}...")
    all_ids = load_patent_ids(cfg['patent_ids_file'])
    print(f"  Total unique IDs: {len(all_ids):,}")

    # Load progress
    fetched_ids = load_progress(cfg['progress_file'])
    if fetched_ids:
        print(f"  Already fetched: {len(fetched_ids):,}")

    # Filter remaining
    remaining_ids = [pid for pid in all_ids if pid not in fetched_ids]
    print(f"  Remaining: {len(remaining_ids):,}")

    if not remaining_ids:
        print("\nAll patents already fetched!")
        return

    # Initialize fetcher
    fetcher = PatentsViewFetcher(api_key=cfg['api_key'])

    # Prepare output files
    output_dir = Path(cfg['output_dir'])
    output_dir.mkdir(parents=True, exist_ok=True)

    patents_file = output_dir / "patents_metadata.csv"
    inventors_file = output_dir / "inventors.csv"

    file_exists = patents_file.exists() and patents_file.stat().st_size > 0

    pf = open(patents_file, 'a' if file_exists else 'w', newline='', encoding='utf-8-sig')
    inv_f = open(inventors_file, 'a' if file_exists else 'w', newline='', encoding='utf-8-sig')

    patents_writer = csv.writer(pf)
    inventors_writer = csv.writer(inv_f)

    if not file_exists:
        patents_writer.writerow([
            'patent_id', 'title', 'type', 'date', 'abstract',
            'num_citations', 'assignee', 'assignee_type', 'cpc_codes'
        ])
        inventors_writer.writerow([
            'patent_id', 'inventor_sequence', 'inventor_id', 'first_name', 'last_name'
        ])

    # Fetch in batches
    batch_size = cfg['batch_size']
    total_batches = (len(remaining_ids) - 1) // batch_size + 1
    start_time = time.time()
    total_fetched = 0

    print(f"\nFetching patents ({batch_size} per batch)...")

    for batch_idx in range(0, len(remaining_ids), batch_size):
        batch = remaining_ids[batch_idx:batch_idx + batch_size]
        batch_num = batch_idx // batch_size + 1

        # ETA calculation
        if total_fetched > 0:
            elapsed = time.time() - start_time
            rate = total_fetched / elapsed
            remaining = len(remaining_ids) - batch_idx
            eta_min = int(remaining / rate / 60) if rate > 0 else 0
            eta_str = f"ETA: {eta_min}m"
        else:
            eta_str = ""

        print(f"  Batch {batch_num}/{total_batches} {eta_str}", end='', flush=True)

        results = fetcher.fetch_patents_by_ids(batch, batch_size=len(batch))

        if not results:
            print(" - no results")
            continue

        # Process and save results
        for p in results:
            pid = p.get('patent_id', '')
            assignees = p.get('assignees', []) or []
            cpc_list = p.get('cpc_current', []) or []

            patents_writer.writerow([
                pid,
                p.get('patent_title', ''),
                p.get('patent_type', ''),
                p.get('patent_date', ''),
                p.get('patent_abstract', ''),
                p.get('patent_num_us_patents_cited', ''),
                assignees[0].get('assignee_organization', '') if assignees else '',
                assignees[0].get('assignee_type', '') if assignees else '',
                ';'.join([c.get('cpc_group_id', '') for c in cpc_list[:5]])
            ])

            for inv in p.get('inventors', []) or []:
                inventors_writer.writerow([
                    pid,
                    inv.get('inventor_sequence', ''),
                    inv.get('inventor_id', ''),
                    inv.get('inventor_name_first', ''),
                    inv.get('inventor_name_last', '')
                ])

            fetched_ids.add(pid)

        total_fetched += len(results)
        print(f" - got {len(results)}")

        # Save progress every 10 batches
        if batch_num % 10 == 0:
            pf.flush()
            inv_f.flush()
            save_progress(cfg['progress_file'], fetched_ids)

    # Cleanup
    pf.close()
    inv_f.close()
    save_progress(cfg['progress_file'], fetched_ids)

    # Summary
    elapsed = time.time() - start_time
    print(f"\n{'=' * 60}")
    print("COMPLETE")
    print(f"{'=' * 60}")
    print(f"  Patents fetched: {total_fetched:,}")
    print(f"  Time: {elapsed/60:.1f} minutes")
    print(f"  Output: {patents_file}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
