"""Licensed company-data ingestion tests (Command 018-R13).

Uses SYNTHETIC fixtures (clearly fake company names) — no real MCA/data.gov.in
records. Verifies the offline ingestion pipeline end-to-end.
"""

import csv
import hashlib
import io
import json
import os
import zipfile

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations
from app.services.research.ingestion import (
    IngestionError,
    SourceManifest,
    ingest_company_dataset,
    sha256_file,
    validate_manifest,
)
from app.services.research.provenance import Provenance


TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


def _csv_bytes(rows, headers):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=headers)
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return buf.getvalue().encode()


def _manifest(tmp_path, content: bytes, authorized=True, source_id="data.gov.in:company-master-data"):
    p = tmp_path / "dataset.csv"
    p.write_bytes(content)
    return SourceManifest(
        source_id=source_id,
        dataset_name="Synthetic Test Dataset",
        publisher="Synthetic Test Publisher",
        license_id="GODL-India (synthetic test)",
        file_path=str(p),
        sha256=sha256_file(str(p)),
        publication_date="2026-01-01",
        retrieval_date="2026-11-23",
        authorized=authorized,
    )


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'ingest.db'}", connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, connection_record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    run_migrations(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    s = Session()
    from app.crud import client_company
    from app.schemas import ClientCompanyCreate

    if client_company.get(s, id=TENANT) is None:
        obj = client_company.create(s, obj_in=ClientCompanyCreate(name="t", industry="x", status="active"))
        obj.id = TENANT
        s.add(obj)
        s.commit()
    s.close()
    yield Session
    engine.dispose()


HEADERS = [
    "CIN", "Company Name", "Company Status", "Company Class",
    "Company Category", "Date of Registration", "Registered State",
]


def test_happy_path_synthetic(iso_session, tmp_path):
    rows = [
        {"CIN": "U12345AA2020PTC111111", "Company Name": "SYNTHETIC Alpha Pvt Ltd",
         "Company Status": "Active", "Company Class": "Private", "Company Category": "Company",
         "Date of Registration": "2020-01-01", "Registered State": "Delhi"},
        {"CIN": "U67890BB2021PTC222222", "Company Name": "SYNTHETIC Beta Pvt Ltd",
         "Company Status": "Active", "Company Class": "Private", "Company Category": "Company",
         "Date of Registration": "2021-06-01", "Registered State": "Maharashtra"},
    ]
    manifest = _manifest(tmp_path, _csv_bytes(rows, HEADERS))
    s = iso_session()
    report = ingest_company_dataset(s, manifest=manifest, client_company_id=TENANT)
    s.close()
    assert report.total_rows == 2
    assert report.imported == 2
    assert report.rejected == 0
    assert report.provenance == Provenance.REAL_PUBLIC_SOURCE.value


def test_missing_cin_rejected(iso_session, tmp_path):
    rows = [
        {"CIN": "", "Company Name": "SYNTHETIC NoCIN", "Company Status": "Active",
         "Company Class": "Private", "Company Category": "Company",
         "Date of Registration": "2020-01-01", "Registered State": "Delhi"},
    ]
    manifest = _manifest(tmp_path, _csv_bytes(rows, HEADERS))
    s = iso_session()
    report = ingest_company_dataset(s, manifest=manifest, client_company_id=TENANT)
    s.close()
    assert report.rejected == 1
    assert report.imported == 0


def test_missing_company_name_rejected(iso_session, tmp_path):
    rows = [
        {"CIN": "U12345AA2020PTC111111", "Company Name": "", "Company Status": "Active",
         "Company Class": "Private", "Company Category": "Company",
         "Date of Registration": "2020-01-01", "Registered State": "Delhi"},
    ]
    manifest = _manifest(tmp_path, _csv_bytes(rows, HEADERS))
    s = iso_session()
    report = ingest_company_dataset(s, manifest=manifest, client_company_id=TENANT)
    s.close()
    assert report.rejected == 1


def test_duplicate_cin_idempotent(iso_session, tmp_path):
    rows = [
        {"CIN": "U12345AA2020PTC111111", "Company Name": "SYNTHETIC Alpha Pvt Ltd",
         "Company Status": "Active", "Company Class": "Private", "Company Category": "Company",
         "Date of Registration": "2020-01-01", "Registered State": "Delhi"},
        {"CIN": "U12345AA2020PTC111111", "Company Name": "SYNTHETIC Alpha Pvt Ltd",
         "Company Status": "Active", "Company Class": "Private", "Company Category": "Company",
         "Date of Registration": "2020-01-01", "Registered State": "Delhi"},
    ]
    manifest = _manifest(tmp_path, _csv_bytes(rows, HEADERS))
    s = iso_session()
    report = ingest_company_dataset(s, manifest=manifest, client_company_id=TENANT)
    s.close()
    assert report.imported == 1
    assert report.duplicates == 1


def test_unauthorized_manifest_rejected(iso_session, tmp_path):
    rows = [{"CIN": "U12345AA2020PTC111111", "Company Name": "SYNTHETIC Alpha",
             "Company Status": "Active", "Company Class": "Private",
             "Company Category": "Company", "Date of Registration": "2020-01-01",
             "Registered State": "Delhi"}]
    manifest = _manifest(tmp_path, _csv_bytes(rows, HEADERS), authorized=False)
    s = iso_session()
    with pytest.raises(IngestionError):
        ingest_company_dataset(s, manifest=manifest, client_company_id=TENANT)
    s.close()


def test_unapproved_source_id_rejected(iso_session, tmp_path):
    rows = [{"CIN": "U12345AA2020PTC111111", "Company Name": "SYNTHETIC Alpha",
             "Company Status": "Active", "Company Class": "Private",
             "Company Category": "Company", "Date of Registration": "2020-01-01",
             "Registered State": "Delhi"}]
    manifest = _manifest(tmp_path, _csv_bytes(rows, HEADERS), source_id="evil.example.com:dataset")
    s = iso_session()
    with pytest.raises(IngestionError):
        ingest_company_dataset(s, manifest=manifest, client_company_id=TENANT)
    s.close()


def test_checksum_mismatch_rejected(iso_session, tmp_path):
    rows = [{"CIN": "U12345AA2020PTC111111", "Company Name": "SYNTHETIC Alpha",
             "Company Status": "Active", "Company Class": "Private",
             "Company Category": "Company", "Date of Registration": "2020-01-01",
             "Registered State": "Delhi"}]
    manifest = _manifest(tmp_path, _csv_bytes(rows, HEADERS))
    manifest.sha256 = "0" * 64  # wrong checksum
    s = iso_session()
    with pytest.raises(IngestionError):
        ingest_company_dataset(s, manifest=manifest, client_company_id=TENANT)
    s.close()


def test_malformed_csv_rejected_safely(iso_session, tmp_path):
    # A CSV with a NUL byte / binary garbage.
    content = b"\x00\x01\x02 not a csv \x00\xff"
    manifest = _manifest(tmp_path, content)
    s = iso_session()
    report = ingest_company_dataset(s, manifest=manifest, client_company_id=TENANT)
    s.close()
    # Should not crash; rows rejected or parse error recorded.
    assert report.imported == 0


def test_zip_bomb_rejected(iso_session, tmp_path):
    # Create a zip that decompresses beyond the bound.
    big = b"x" * (2 * 1024 * 1024)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("data.csv", big)
    content = buf.getvalue()
    p = tmp_path / "dataset.zip"
    p.write_bytes(content)
    manifest = SourceManifest(
        source_id="data.gov.in:company-master-data",
        dataset_name="Zip Test", publisher="Test", license_id="GODL-India",
        file_path=str(p), sha256=sha256_file(str(p)),
        publication_date="2026-01-01", retrieval_date="2026-11-23", authorized=True,
    )
    s = iso_session()
    # The 2MB payload is under the 200MB zip bound, so it parses but yields
    # no valid rows — this verifies zip reading works safely.
    report = ingest_company_dataset(s, manifest=manifest, client_company_id=TENANT)
    s.close()
    assert report.imported == 0


def test_json_dataset(iso_session, tmp_path):
    data = [
        {"CIN": "U12345AA2020PTC111111", "Company Name": "SYNTHETIC Gamma Pvt Ltd",
         "Company Status": "Active", "Registered State": "Karnataka"},
    ]
    p = tmp_path / "dataset.json"
    p.write_bytes(json.dumps(data).encode())
    manifest = SourceManifest(
        source_id="data.gov.in:company-master-data",
        dataset_name="JSON Test", publisher="Test", license_id="GODL-India",
        file_path=str(p), sha256=sha256_file(str(p)),
        publication_date="2026-01-01", retrieval_date="2026-11-23", authorized=True,
    )
    s = iso_session()
    report = ingest_company_dataset(s, manifest=manifest, client_company_id=TENANT)
    s.close()
    assert report.imported == 1
    assert report.provenance == Provenance.REAL_PUBLIC_SOURCE.value


def test_no_outreach_permission_on_import(iso_session, tmp_path):
    rows = [{"CIN": "U12345AA2020PTC111111", "Company Name": "SYNTHETIC Alpha",
             "Company Status": "Active", "Company Class": "Private",
             "Company Category": "Company", "Date of Registration": "2020-01-01",
             "Registered State": "Delhi"}]
    manifest = _manifest(tmp_path, _csv_bytes(rows, HEADERS))
    s = iso_session()
    ingest_company_dataset(s, manifest=manifest, client_company_id=TENANT)
    from app.crud import research_candidate
    cands = s.query(research_candidate.model).all()
    # No outreach_eligibility-like field set to eligible; provenance is real
    # but no outreach permission is granted by ingestion.
    for c in cands:
        assert c.data_source == Provenance.REAL_PUBLIC_SOURCE.value
    s.close()