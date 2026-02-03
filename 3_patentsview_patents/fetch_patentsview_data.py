#!/usr/bin/env python3
"""
PatentsView Data Fetcher
Fetch patent data from PatentsView API.

API Documentation: https://patentsview.org/apis/api-endpoints
API Key Request: https://patentsview.org/apis/keyrequest

Rate Limit: 45 requests/minute
"""

import requests
import csv
import json
import time
from typing import List, Dict, Optional
from pathlib import Path


class PatentsViewFetcher:
    def __init__(self, api_key: str):
        """
        Initialize PatentsView API fetcher.

        Args:
            api_key: Your PatentsView API key (get from https://patentsview.org/apis/keyrequest)
        """
        self.base_url = "https://search.patentsview.org/api/v1/patent"
        self.api_key = api_key
        self.session = requests.Session()
        self.session.headers.update({'X-Api-Key': api_key})

        # Rate limiting: 45 requests/minute
        self.min_request_interval = 60.0 / 45.0
        self.last_request_time = 0
        self.max_retries = 5

    def _wait_for_rate_limit(self):
        """Ensure we don't exceed rate limit."""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_request_interval:
            time.sleep(self.min_request_interval - elapsed)
        self.last_request_time = time.time()

    def fetch_patents_by_date(self, start_date: str = "2000-01-01",
                               end_date: str = "2020-12-31",
                               max_results: int = 1000) -> List[Dict]:
        """
        Fetch patents by date range.

        Args:
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
            max_results: Maximum results to fetch

        Returns:
            List of patent dictionaries
        """
        patents = []
        after_cursor = None

        query = {
            "_and": [
                {"_gte": {"patent_date": start_date}},
                {"_lte": {"patent_date": end_date}}
            ]
        }

        fields = [
            "patent_id", "patent_title", "patent_type",
            "patent_date", "patent_abstract", "inventors", "assignees"
        ]

        while len(patents) < max_results:
            options = {"size": 1000}
            if after_cursor:
                options["after"] = after_cursor

            params = {
                'q': json.dumps(query),
                'f': json.dumps(fields),
                'o': json.dumps(options)
            }

            self._wait_for_rate_limit()
            try:
                response = self.session.get(self.base_url, params=params, timeout=60)
                response.raise_for_status()
                data = response.json()
                results = data.get('patents', [])

                if not results:
                    break

                patents.extend(results)
                print(f"Fetched {len(patents):,} patents...")

                after_cursor = results[-1].get('patent_id') if results else None
                if len(results) < 1000:
                    break

            except Exception as e:
                print(f"Error: {e}")
                break

        return patents[:max_results]

    def fetch_patents_by_ids(self, patent_ids: List[str], batch_size: int = 80) -> List[Dict]:
        """
        Fetch patents by ID list.

        Args:
            patent_ids: List of patent IDs (e.g., ["9023377", "10131658"])
            batch_size: Batch size per request (max ~80 due to URL length limit)

        Returns:
            List of patent dictionaries
        """
        all_patents = []
        total_batches = (len(patent_ids) - 1) // batch_size + 1

        fields = [
            "patent_id", "patent_title", "patent_type", "patent_date",
            "patent_abstract", "patent_num_us_patents_cited",
            "inventors", "assignees", "cpc_current"
        ]

        for batch_idx in range(0, len(patent_ids), batch_size):
            batch = patent_ids[batch_idx:batch_idx + batch_size]
            batch_num = batch_idx // batch_size + 1

            query = {"_or": [{"patent_id": pid} for pid in batch]} if len(batch) > 1 else {"patent_id": batch[0]}

            params = {
                'q': json.dumps(query),
                'f': json.dumps(fields),
                'o': json.dumps({"size": len(batch)})
            }

            self._wait_for_rate_limit()
            try:
                response = self.session.get(self.base_url, params=params, timeout=60)

                if response.status_code == 400:
                    print(f"Batch {batch_num}: 400 Error (URL too long?)")
                    continue

                response.raise_for_status()
                results = response.json().get('patents', [])
                all_patents.extend(results)
                print(f"Batch {batch_num}/{total_batches}: got {len(results)}")

            except Exception as e:
                print(f"Batch {batch_num} error: {e}")
                continue

        return all_patents

    def extract_patents_data(self, patents: List[Dict]) -> List[Dict]:
        """Extract flattened patent data."""
        data = []
        for p in patents:
            assignees = p.get('assignees', []) or []
            cpc_list = p.get('cpc_current', []) or []

            data.append({
                'patent_id': p.get('patent_id', ''),
                'title': p.get('patent_title', ''),
                'patent_type': p.get('patent_type', ''),
                'patent_date': p.get('patent_date', ''),
                'patent_abstract': p.get('patent_abstract', ''),
                'num_citations': p.get('patent_num_us_patents_cited', ''),
                'assignee': assignees[0].get('assignee_organization', '') if assignees else '',
                'assignee_type': assignees[0].get('assignee_type', '') if assignees else '',
                'cpc_codes': ';'.join([c.get('cpc_group_id', '') for c in cpc_list[:5]])
            })
        return data

    def extract_inventors_data(self, patents: List[Dict]) -> List[Dict]:
        """Extract inventor data."""
        data = []
        for p in patents:
            patent_id = p.get('patent_id', '')
            for inv in p.get('inventors', []) or []:
                data.append({
                    'patent_id': patent_id,
                    'inventor_sequence': inv.get('inventor_sequence', ''),
                    'inventor_id': inv.get('inventor_id', ''),
                    'first_name': inv.get('inventor_name_first', ''),
                    'last_name': inv.get('inventor_name_last', '')
                })
        return data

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
    API_KEY = "YOUR_API_KEY_HERE"  # Get from https://patentsview.org/apis/keyrequest

    fetcher = PatentsViewFetcher(api_key=API_KEY)

    # Fetch by date range
    patents = fetcher.fetch_patents_by_date(
        start_date="2020-01-01",
        end_date="2020-12-31",
        max_results=100
    )

    # Save data
    fetcher.save_to_csv(fetcher.extract_patents_data(patents), "output/patents.csv")
    fetcher.save_to_csv(fetcher.extract_inventors_data(patents), "output/inventors.csv")
