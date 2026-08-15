"""
Quick helper to load sample_data/sample_documents.json into a running
instance of the API. Useful before recording the demo video so you're
not starting from an empty database.

Usage:
    python seed_data.py                 (assumes app is running on localhost:8000)
    python seed_data.py --url http://localhost:8000
"""
import json
import argparse
import sys
import requests


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--file", default="sample_data/sample_documents.json")
    args = parser.parse_args()

    with open(args.file) as f:
        documents = json.load(f)

    print(f"Seeding {len(documents)} documents into {args.url} ...")

    success, failed = 0, 0
    for doc in documents:
        resp = requests.post(f"{args.url}/documents", json=doc)
        if resp.status_code == 201:
            print(f"  ✓ {doc['title']}")
            success += 1
        elif resp.status_code == 409:
            print(f"  - {doc['title']} (already exists, skipping)")
        else:
            print(f"  ✗ {doc['title']} -> {resp.status_code}: {resp.text}")
            failed += 1

    print(f"\nDone. {success} created, {failed} failed.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
