#!/usr/bin/env python3
"""
Fetch Papers by Institution from OpenAlex API

This script fetches all papers from a specific institution within a date range.

Usage:
    python fetch_institution_papers.py

Configuration:
    Edit the CONFIG section below to set your parameters.

Output:
    - output/works_{institution}_{start}_{end}.csv
    - output/authors_{institution}_{start}_{end}.csv
    - output/references_{institution}_{start}_{end}.csv
    - output/concepts_{institution}_{start}_{end}.csv
    - output/institutions_{institution}_{start}_{end}.csv
    - output/venues_{institution}_{start}_{end}.csv
"""

import sys
from pathlib import Path
from datetime import datetime

# Import the OpenAlex fetcher library
from fetch_openalex_data import OpenAlexFetcher

# ============================================================
# CONFIGURATION - Edit these parameters
# ============================================================

CONFIG = {
    # Your email for OpenAlex polite pool (10x faster rate limits)
    "email": "your-email@example.com",

    # Institution OpenAlex ID
    # Find your institution: https://openalex.org/institutions
    # Examples:
    #   Northwestern University: I111979921
    #   MIT: I63966007
    #   Stanford: I97018004
    "institution_id": "I111979921",
    "institution_name": "Northwestern University",

    # Publication year range
    "start_year": 2000,
    "end_year": 2020,

    # Output directory
    "output_dir": "output"
}

# ============================================================


class InstitutionPapersFetcher(OpenAlexFetcher):
    """Fetch all papers from a specific institution."""

    def __init__(self, config: dict):
        super().__init__(email=config["email"])
        self.config = config
        self.output_dir = Path(config["output_dir"])
        self.output_dir.mkdir(exist_ok=True)

    def get_total_count(self) -> int:
        """Get total number of papers matching the filter."""
        params = {
            'filter': f"institutions.id:{self.config['institution_id']},"
                      f"publication_year:{self.config['start_year']}-{self.config['end_year']}",
            'per-page': 1
        }
        if self.email:
            params['mailto'] = self.email

        try:
            response = self.session.get(f"{self.base_url}/works", params=params, timeout=30)
            response.raise_for_status()
            return response.json().get('meta', {}).get('count', 0)
        except Exception as e:
            print(f"Error getting count: {e}")
            return 0

    def run(self):
        """Main execution method."""
        start_time = datetime.now()
        cfg = self.config

        print("=" * 60)
        print("OpenAlex Institution Papers Fetcher")
        print("=" * 60)
        print(f"Institution: {cfg['institution_name']}")
        print(f"Institution ID: {cfg['institution_id']}")
        print(f"Year Range: {cfg['start_year']}-{cfg['end_year']}")
        print("=" * 60)

        # Get total count
        total_count = self.get_total_count()
        print(f"\nTotal papers to fetch: {total_count:,}")

        if total_count == 0:
            print("No papers found!")
            return

        # Build filter and fetch
        filter_str = (f"institutions.id:{cfg['institution_id']},"
                      f"publication_year:{cfg['start_year']}-{cfg['end_year']}")

        print(f"\nFetching papers (this may take a while)...")
        works = self.fetch_works_cursor(filters=filter_str, max_results=None)
        print(f"\nTotal papers fetched: {len(works):,}")

        if not works:
            return

        # Extract all data types
        print("\nExtracting data...")
        works_data = self.extract_works_data(works)
        references_data = self.extract_references_data(works)
        authors_data = self.extract_authors_data(works)
        institutions_data = self.extract_institutions_data(works)
        concepts_data = self.extract_concepts_data(works)
        venues_data = self.extract_venues_data(works)

        # Save all data
        suffix = f"{cfg['start_year']}_{cfg['end_year']}"
        print(f"\nSaving data to {self.output_dir}/")

        self.save_to_csv(works_data, str(self.output_dir / f"works_{suffix}.csv"))
        self.save_to_csv(references_data, str(self.output_dir / f"references_{suffix}.csv"))
        self.save_to_csv(authors_data, str(self.output_dir / f"authors_{suffix}.csv"))
        self.save_to_csv(institutions_data, str(self.output_dir / f"institutions_{suffix}.csv"))
        self.save_to_csv(concepts_data, str(self.output_dir / f"concepts_{suffix}.csv"))
        self.save_to_csv(venues_data, str(self.output_dir / f"venues_{suffix}.csv"))

        # Summary
        duration = datetime.now() - start_time
        print(f"\n{'=' * 60}")
        print("COMPLETE")
        print(f"{'=' * 60}")
        print(f"Papers: {len(works_data):,}")
        print(f"References: {len(references_data):,}")
        print(f"Authors: {len(authors_data):,}")
        print(f"Institutions: {len(institutions_data):,}")
        print(f"Concepts: {len(concepts_data):,}")
        print(f"Venues: {len(venues_data):,}")
        print(f"Duration: {duration}")
        print(f"{'=' * 60}")


def main():
    fetcher = InstitutionPapersFetcher(CONFIG)
    fetcher.run()


if __name__ == "__main__":
    main()
