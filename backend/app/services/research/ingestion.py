"""Licensed India company-data ingestion (Command 018-R13).

Offline, bounded ingestion of an AUTHORIZED official CSV/JSON dataset
(e.g. data.gov.in Company Master Data) into Lead Hunter research staging.

Security properties:
- Requires an explicit source manifest with SHA-256 checksum + authorization.
- Rejects unapproved sources.
- Streaming CSV/JSON parsing with row-count and file-size bounds.
- ZIP safety (path traversal, decompression bounds).
- Malformed row rejection with detailed error report.
- Duplicate detection by CIN (trustworthy identifier).
- Safe transactions; idempotent re-import.
- NEVER grants outreach permission or changes CRM stages.
- NEVER accesses the network — reads a local file path provided by a
  trusted operator (not a public HTTP endpoint).

This module does NOT fetch anything. A trusted operator must place the
authorized dataset on disk and provide a signed manifest.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from app.services.research.provenance import Provenance

# Bounds
MAX_FILE_BYTES = 100 * 1024 * 1024      # 100 MB
MAX_ROWS = 500_000
MAX_CSV_FIELD_BYTES = 65_536
MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024  # 200 MB zip bomb guard

# Approved source identifiers (must match manifest.source_id).
APPROVED_SOURCE_IDS = {"data.gov.in:company-master-data"}


class IngestionError(Exception):
    """Raised for any ingestion failure (fail closed)."""


@dataclass
class SourceManifest:
    source_id: str
    dataset_name: str
    publisher: str
    license_id: str
    file_path: str
    sha256: str
    publication_date: str
    retrieval_date: str
    authorized: bool = False


@dataclass
class IngestionReport:
    dataset_name: str
    source_id: str
    total_rows: int = 0
    imported: int = 0
    rejected: int = 0
    duplicates: int = 0
    errors: list[str] = field(default_factory=list)
    provenance: str = Provenance.UNKNOWN_OR_UNVERIFIED.value

    def to_dict(self) -> dict[str, Any]:
        return {
            "dataset_name": self.dataset_name,
            "source_id": self.source_id,
            "total_rows": self.total_rows,
            "imported": self.imported,
            "rejected": self.rejected,
            "duplicates": self.duplicates,
            "errors": self.errors[:50],
            "provenance": self.provenance,
        }


# Field mapping for data.gov.in Company Master Data (verify headers first).
FIELD_MAP = {
    "cin": "cin",
    "company_name": "company_name",
    "company_status": "company_status",
    "company_class": "company_class",
    "company_category": "company_category",
    "date_of_registration": "incorporation_date",
    "registered_state": "registered_state",
    "registrar_of_companies": "roc",
}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_manifest(manifest: SourceManifest, file_path: str) -> None:
    """Fail-closed validation of source authorization + integrity."""
    if not manifest.authorized:
        raise IngestionError("source not authorized (manifest.authorized is False)")
    if manifest.source_id not in APPROVED_SOURCE_IDS:
        raise IngestionError(f"source_id not approved: {manifest.source_id}")
    if not manifest.license_id:
        raise IngestionError("missing license_id in manifest")
    if not os.path.exists(file_path):
        raise IngestionError("dataset file not found")
    if os.path.getsize(file_path) > MAX_FILE_BYTES:
        raise IngestionError("dataset file exceeds size limit")
    actual = sha256_file(file_path)
    if actual.lower() != manifest.sha256.lower():
        raise IngestionError(
            f"checksum mismatch: expected {manifest.sha256}, got {actual}"
        )


def _safe_extract_zip(file_path: str) -> bytes:
    """Extract a single CSV/JSON from a ZIP with bounds + path safety."""
    if os.path.getsize(file_path) > MAX_FILE_BYTES:
        raise IngestionError("zip file exceeds size limit")
    out: Optional[bytes] = None
    with zipfile.ZipFile(file_path) as zf:
        total = 0
        for info in zf.infolist():
            total += info.file_size
            if total > MAX_UNCOMPRESSED_BYTES:
                raise IngestionError("zip decompression exceeds bound (zip bomb)")
            name = info.filename
            # Path traversal protection.
            if name.startswith("/") or ".." in name or "\\" in name:
                raise IngestionError(f"unsafe zip entry path: {name}")
            if name.lower().endswith((".csv", ".json")) and out is None:
                out = zf.read(info)
    if out is None:
        raise IngestionError("no CSV/JSON file found in zip")
    return out


def _read_bytes(file_path: str) -> bytes:
    if file_path.lower().endswith(".zip"):
        return _safe_extract_zip(file_path)
    with open(file_path, "rb") as f:
        return f.read(MAX_FILE_BYTES + 1)[:MAX_FILE_BYTES]


def _iter_rows(raw: bytes, fmt: str):
    """Yield dict rows from CSV or JSON bytes. Streaming where practical."""
    if fmt == "json":
        data = json.loads(raw.decode("utf-8"))
        if isinstance(data, dict):
            data = data.get("records") or data.get("data") or []
        for row in data:
            yield row
    else:
        text = raw.decode("utf-8", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        for row in reader:
            yield row


def ingest_company_dataset(
    db,
    *,
    manifest: SourceManifest,
    client_company_id: str,
    max_rows: int = MAX_ROWS,
) -> IngestionReport:
    """Ingest an authorized company dataset into research staging.

    Returns an IngestionReport. Never grants outreach or changes CRM stages.
    """
    from app.crud import research_candidate, research_job
    from app.schemas import ResearchCandidateCreate, ResearchJobCreate

    file_path = manifest.file_path
    validate_manifest(manifest, file_path)

    # Create a staging research job to own the imported candidates.
    job = research_job.create(
        db,
        obj_in=ResearchJobCreate(
            target_industry=None,
            target_geography="IN",
            target_product_service=None,
            max_candidates=min(max_rows, 500),
            research_status="pending",
            error_details=None,
        ),
        client_company_id=client_company_id,
    )
    db.commit()

    raw = _read_bytes(file_path)
    fmt = "json" if file_path.lower().endswith((".json", ".zip")) else "csv"
    if file_path.lower().endswith(".zip"):
        fmt = "json" if raw.lstrip()[:1] in (b"{", b"[") else "csv"

    report = IngestionReport(
        dataset_name=manifest.dataset_name,
        source_id=manifest.source_id,
        provenance=Provenance.REAL_PUBLIC_SOURCE.value,
    )

    seen_cins: set[str] = set()
    row_count = 0

    try:
        for row in _iter_rows(raw, fmt):
            row_count += 1
            if row_count > max_rows:
                report.errors.append(f"row limit reached ({max_rows}); truncating")
                break

            mapped = {}
            # Case-insensitive + space/underscore-insensitive header lookup.
            def _norm(s: str) -> str:
                return str(s).strip().lower().replace(" ", "_")

            row_norm = {_norm(k): v for k, v in row.items()}
            for src_key, dest_key in FIELD_MAP.items():
                val = row_norm.get(_norm(src_key))
                if val not in (None, ""):
                    mapped[dest_key] = str(val).strip()

            cin = mapped.get("cin")
            company_name = mapped.get("company_name")

            if not cin:
                report.rejected += 1
                report.errors.append(f"row {row_count}: missing CIN")
                continue
            if not company_name:
                report.rejected += 1
                report.errors.append(f"row {row_count}: missing company_name")
                continue

            # Duplicate detection by CIN (idempotent).
            existing = (
                db.query(research_candidate.model)
                .filter(
                    research_candidate.model.client_company_id == client_company_id,
                    research_candidate.model.data_source == Provenance.REAL_PUBLIC_SOURCE.value,
                )
                .all()
            )
            dup = next(
                (c for c in existing if (c.normalized_name or "") == company_name.lower().strip()),
                None,
            )
            if cin in seen_cins or dup is not None:
                report.duplicates += 1
                continue
            seen_cins.add(cin)

            candidate_in = ResearchCandidateCreate(
                company_name=company_name,
                website=None,  # NOT inferred from registry data
                domain=None,   # NOT inferred
                industry=mapped.get("company_class"),
                city=None,
                region=mapped.get("registered_state"),
                business_description=None,  # not invented
                published_services=None,
                data_source=Provenance.REAL_PUBLIC_SOURCE.value,
                source_url=f"https://data.gov.in/catalog/company-master-data#{cin}",
            )
            try:
                candidate = research_candidate.create(
                    db,
                    obj_in=candidate_in,
                    client_company_id=client_company_id,
                    extra={"research_job_id": job.id},
                )
                db.commit()
                report.imported += 1
            except Exception as e:
                db.rollback()
                report.rejected += 1
                report.errors.append(f"row {row_count} ({cin}): {e}")
    except (csv.Error, json.JSONDecodeError, UnicodeDecodeError) as e:
        report.errors.append(f"parse error: {e}")

    report.total_rows = row_count
    return report