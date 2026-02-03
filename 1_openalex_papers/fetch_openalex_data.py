#!/usr/bin/env python3
"""
OpenAlex Data Fetcher
Fetch scholarly data from OpenAlex API and save to structured CSV files.

API Documentation: https://docs.openalex.org/

No API key required, but providing an email enables "polite pool" with better rate limits.
"""

import requests
import csv
import time
from typing import List, Dict, Any
from pathlib import Path


class OpenAlexFetcher:
    def __init__(self, email: str = None):
        """
        Initialize OpenAlex API fetcher.

        Args:
            email: Your email for polite pool (recommended, 10x faster rate limits)
        """
        self.base_url = "https://api.openalex.org"
        self.email = email
        self.session = requests.Session()

    def rebuild_abstract(self, inverted_index: Dict[str, List[int]]) -> str:
        """Rebuild abstract text from inverted index format."""
        if not inverted_index:
            return ""
        word_positions = []
        for word, positions in inverted_index.items():
            for pos in positions:
                word_positions.append((pos, word))
        word_positions.sort(key=lambda x: x[0])
        return " ".join([word for _, word in word_positions])

    def fetch_works_cursor(self, filters: str = None, per_page: int = 200,
                           max_results: int = None) -> List[Dict]:
        """
        Fetch works using cursor-based pagination (supports >10,000 results).

        Args:
            filters: Filter string (e.g., 'institutions.id:I111979921,publication_year:2000-2020')
            per_page: Results per page (max 200)
            max_results: Maximum total results (None for all)

        Returns:
            List of work dictionaries
        """
        works = []
        cursor = "*"
        page_num = 0

        params = {'per-page': min(per_page, 200)}
        if self.email:
            params['mailto'] = self.email
        if filters:
            params['filter'] = filters

        while True:
            params['cursor'] = cursor
            page_num += 1

            try:
                response = self.session.get(f"{self.base_url}/works", params=params, timeout=60)
                response.raise_for_status()
                data = response.json()
                results = data.get('results', [])

                if not results:
                    break

                works.extend(results)
                print(f"Page {page_num}: {len(results)} works (total: {len(works):,})")

                cursor = data.get('meta', {}).get('next_cursor')
                if not cursor:
                    break
                if max_results and len(works) >= max_results:
                    break

                time.sleep(0.1)  # Rate limiting

            except Exception as e:
                print(f"Error on page {page_num}: {e}")
                time.sleep(2)
                continue

        return works[:max_results] if max_results else works

    def extract_works_data(self, works: List[Dict]) -> List[Dict]:
        """Extract works table data."""
        return [{
            'paper_id': w.get('id', '').replace('https://openalex.org/', ''),
            'doi': w.get('doi', ''),
            'title': w.get('title', ''),
            'publication_year': w.get('publication_year', ''),
            'publication_date': w.get('publication_date', ''),
            'cited_by_count': w.get('cited_by_count', 0),
            'abstract_text': self.rebuild_abstract(w.get('abstract_inverted_index')),
            'grants': "; ".join([g.get('funder_display_name', '') for g in w.get('grants', []) if g.get('funder_display_name')])
        } for w in works]

    def extract_references_data(self, works: List[Dict]) -> List[Dict]:
        """Extract citation references."""
        refs = []
        for w in works:
            work_id = w.get('id', '').replace('https://openalex.org/', '')
            for idx, ref in enumerate(w.get('referenced_works', []), 1):
                refs.append({
                    'paper_id': work_id,
                    'reference_sequence': idx,
                    'referenced_paper_id': ref.replace('https://openalex.org/', '')
                })
        return refs

    def extract_authors_data(self, works: List[Dict]) -> List[Dict]:
        """Extract author information."""
        authors = []
        for w in works:
            work_id = w.get('id', '').replace('https://openalex.org/', '')
            for idx, auth in enumerate(w.get('authorships', []), 1):
                author = auth.get('author', {}) or {}
                authors.append({
                    'paper_id': work_id,
                    'author_sequence': idx,
                    'author_id': (author.get('id') or '').replace('https://openalex.org/', ''),
                    'author_name': author.get('display_name', ''),
                    'author_position': auth.get('author_position', '')
                })
        return authors

    def extract_institutions_data(self, works: List[Dict]) -> List[Dict]:
        """Extract institution affiliations."""
        insts = []
        for w in works:
            work_id = w.get('id', '').replace('https://openalex.org/', '')
            for auth in w.get('authorships', []):
                for inst in auth.get('institutions', []):
                    insts.append({
                        'paper_id': work_id,
                        'institution_id': (inst.get('id') or '').replace('https://openalex.org/', ''),
                        'institution_name': inst.get('display_name', ''),
                        'country_code': inst.get('country_code', ''),
                        'institution_type': inst.get('type', '')
                    })
        return insts

    def extract_concepts_data(self, works: List[Dict]) -> List[Dict]:
        """Extract research concepts/topics."""
        concepts = []
        for w in works:
            work_id = w.get('id', '').replace('https://openalex.org/', '')
            for topic in w.get('topics', []) or w.get('concepts', []):
                concepts.append({
                    'paper_id': work_id,
                    'concept_name': topic.get('display_name', ''),
                    'concept_score': topic.get('score', 0)
                })
        return concepts

    def extract_venues_data(self, works: List[Dict]) -> List[Dict]:
        """Extract publication venues."""
        venues = []
        seen = set()
        for w in works:
            work_id = w.get('id', '').replace('https://openalex.org/', '')
            loc = w.get('primary_location', {})
            if loc:
                source = loc.get('source', {})
                if source:
                    name = source.get('display_name', '')
                    if name and name not in seen:
                        venues.append({'paper_id': work_id, 'source_name': name})
                        seen.add(name)
        return venues

    @staticmethod
    def save_to_csv(data: List[Dict], filepath: str):
        """Save data to CSV file."""
        if not data:
            print(f"No data to save for {filepath}")
            return
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)
        print(f"Saved {len(data):,} rows to {filepath}")


if __name__ == "__main__":
    # Example usage
    fetcher = OpenAlexFetcher(email="your-email@example.com")

    # Fetch recent AI papers
    works = fetcher.fetch_works_cursor(
        filters="concepts.id:C154945302,publication_year:2020-2023",
        max_results=100
    )

    # Extract and save data
    fetcher.save_to_csv(fetcher.extract_works_data(works), "output/works.csv")
    fetcher.save_to_csv(fetcher.extract_authors_data(works), "output/authors.csv")
