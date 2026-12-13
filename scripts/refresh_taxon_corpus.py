"""Refresh the pinned Catalogue of Life taxon reference snapshot.

Only a fixed list of accepted species name usages is retrieved. Occurrences,
images, traits, distribution and diagnostic data are deliberately excluded.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DATASET_KEY = "317037"
EXPECTED_RELEASE = "2026-11-20 XR"
EXPECTED_DOI = "10.48580/dgzzc"
EXPECTED_LICENSE = "cc by"
BASE_URL = "https://api.checklistbank.org"
NAMES = (
    "Olea europaea",
    "Quercus ilex",
    "Lavandula angustifolia",
    "Pinus pinea",
    "Salvia rosmarinus",
)
USER_AGENT = "Leafy-Open-Knowledge/0.2 (+https://github.com/leafy-open-knowledge/leafy-open-knowledge)"


def get_json(url: str) -> dict:
    request = Request(url, headers={"Accept": "application/json", "User-Agent": USER_AGENT})
    with urlopen(request, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(f"ChecklistBank returned HTTP {response.status} for {url}")
        return json.load(response)


def fetch_taxon(name: str) -> dict:
    query = urlencode({"q": name, "rank": "species", "status": "accepted", "limit": 100})
    response = get_json(f"{BASE_URL}/dataset/{DATASET_KEY}/nameusage/search?{query}")
    exact = [
        item for item in response.get("result", [])
        if item.get("usage", {}).get("name", {}).get("scientificName") == name
        and item.get("usage", {}).get("name", {}).get("rank") == "species"
        and item.get("usage", {}).get("status") == "accepted"
    ]
    if len(exact) != 1:
        raise RuntimeError(f"Expected exactly one accepted species usage for {name!r}; found {len(exact)}")

    item = exact[0]
    usage = item["usage"]
    taxon_id = str(item["id"])
    classification = [
        {key: ancestor[key] for key in ("id", "name", "authorship", "rank", "status")
         if key in ancestor and ancestor[key] is not None}
        for ancestor in item.get("classification", [])
    ]
    if not classification or classification[-1].get("id") != taxon_id:
        raise RuntimeError(f"Classification does not terminate at matched taxon {name!r}")

    return {
        "record_id": f"col:{DATASET_KEY}:{taxon_id}",
        "taxon_id": taxon_id,
        "scientific_name": usage["name"]["scientificName"],
        "authorship": usage["name"].get("authorship") or "",
        "rank": usage["name"]["rank"],
        "taxonomic_status": usage["status"],
        "classification": classification,
        "source_record_url": f"{BASE_URL}/dataset/{DATASET_KEY}/taxon/{taxon_id}",
        "taxon_page_url": f"https://www.catalogueoflife.org/data/taxon/{taxon_id}",
    }


def build_corpus() -> dict:
    dataset = get_json(f"{BASE_URL}/dataset/{DATASET_KEY}")
    expected = {
        "title": "Catalogue of Life",
        "version": EXPECTED_RELEASE,
        "doi": EXPECTED_DOI,
        "license": EXPECTED_LICENSE,
    }
    for field, value in expected.items():
        actual = str(dataset.get(field, "")).lower() if field == "license" else dataset.get(field)
        if actual != value:
            raise RuntimeError(f"Dataset {field} drift: expected {value!r}, got {actual!r}")

    records = [fetch_taxon(name) for name in NAMES]
    if len({record["taxon_id"] for record in records}) != len(records):
        raise RuntimeError("Duplicate taxon identifiers returned by the source")

    retrieved_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    return {
        "schema_version": "1.0.0",
        "source": {
            "provider": "Catalogue of Life",
            "release": EXPECTED_RELEASE,
            "dataset_key": DATASET_KEY,
            "doi": EXPECTED_DOI,
            "license": {
                "name": "CC BY 4.0",
                "url": "https://creativecommons.org/licenses/by/4.0/",
            },
            "retrieved_at": retrieved_at,
            "citation": (
                "Catalogue of Life (2026). Catalogue of Life, 2026-11-20 XR. "
                "https://doi.org/10.48580/dgzzc. Accessed via ChecklistBank API on "
                f"{retrieved_at[:10]}."
            ),
            "disclaimer": (
                "Taxonomic names and classifications reflect this specific Catalogue of Life release. "
                "The provider does not guarantee accuracy or completeness. This project is independent "
                "and is not endorsed by or affiliated with Catalogue of Life."
            ),
            "dataset_url": "https://www.catalogueoflife.org/data",
            "api_url": f"{BASE_URL}/dataset/{DATASET_KEY}",
        },
        "records": records,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Refresh the pinned Catalogue of Life taxon snapshot.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/taxa/catalogue-of-life-2026-11-20-xr.json"),
    )
    args = parser.parse_args()
    try:
        corpus = build_corpus()
    except (OSError, URLError, TimeoutError, ValueError, RuntimeError, KeyError) as error:
        parser.error(str(error))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(corpus, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(corpus['records'])} taxa from {EXPECTED_RELEASE} to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
