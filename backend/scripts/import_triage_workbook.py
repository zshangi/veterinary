"""Import an approved triage workbook without changing existing content versions."""

from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import (
    TriageContentVersion,
    TriageGuidance,
    TriageGuidanceAvailability,
    TriageQuestion,
    TriageQuestionAnswerType,
    TriageQuestionOption,
    TriageQuestionScope,
    TriageSeverity,
    TriageSymptom,
)

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main", "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
SEVERITIES = (("B", TriageSeverity.green), ("C", TriageSeverity.yellow), ("D", TriageSeverity.red))
QUESTIONS = (
    ("vaccination_status", "حیوان واکسینه شده است", 1),
    ("deworming_status", "حیوان ضد انگل خورده است", 2),
    ("emergency_status", "آیا وضعیت حیوان اورژانسی است؟", 3),
)


def search_normalized(value: str) -> str:
    """Make a search key without changing the stored original text."""
    value = value.replace("\u200c", "").replace("\u200f", "").replace("\u200e", "")
    return re.sub(r"[\s\u0640]+", "", value).casefold()


def cell_value(cell: ET.Element, shared_strings: list[str]) -> str:
    value = cell.find("m:v", NS)
    if value is None:
        return ""
    result = value.text or ""
    if cell.attrib.get("t") == "s" and result:
        return shared_strings[int(result)]
    return result


def read_workbook(path: Path) -> tuple[str, list[dict[str, str | int]]]:
    with ZipFile(path) as archive:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            shared_strings = ["".join(t.text or "" for t in item.findall(".//m:t", NS)) for item in root.findall("m:si", NS)]

        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        targets = {item.attrib["Id"]: item.attrib["Target"] for item in relationships}
        sheets = workbook.findall("m:sheets/m:sheet", NS)
        if len(sheets) != 1:
            raise ValueError(f"Expected exactly one worksheet, found {len(sheets)}")
        sheet = sheets[0]
        sheet_name = sheet.attrib["name"]
        target = targets[sheet.attrib["{" + NS["r"] + "}id"]]
        sheet_path = "xl/" + target.lstrip("/")
        worksheet = ET.fromstring(archive.read(sheet_path))
        rows: list[dict[str, str | int]] = []
        for row in worksheet.findall("m:sheetData/m:row", NS):
            row_number = int(row.attrib["r"])
            if row_number == 1:
                continue
            values: dict[str, str | int] = {"source_row": row_number, "source_sheet": sheet_name}
            for cell in row.findall("m:c", NS):
                column = re.match(r"[A-Z]+", cell.attrib["r"]).group(0)
                if column in {"A", "B", "C", "D"}:
                    values[column] = cell_value(cell, shared_strings)
            # Workbooks may contain formatted but empty rows after the data.
            # Import every row with a symptom title instead of relying on a
            # fixed row limit from an older workbook revision.
            if not str(values.get("A", "")).strip():
                continue
            rows.append(values)
        if not rows:
            raise ValueError("No symptom rows found in workbook")
        return sheet_name, rows


def seed_questions(db) -> None:
    for key, text, display_order in QUESTIONS:
        question = db.scalar(select(TriageQuestion).where(TriageQuestion.question_key == key))
        if question is None:
            question = TriageQuestion(
                question_key=key,
                question_text_original=text,
                answer_type=TriageQuestionAnswerType.single_choice,
                required=True,
                display_order=display_order,
                scope=TriageQuestionScope.global_scope,
            )
            question.options = [
                TriageQuestionOption(option_key="yes", label_original="بله", value="yes", display_order=1),
                TriageQuestionOption(option_key="no", label_original="خیر", value="no", display_order=2),
            ]
            db.add(question)


def import_workbook(path: Path, version: str | None = None) -> dict[str, object]:
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    sheet_name, rows = read_workbook(path)
    with SessionLocal() as db:
        existing = db.scalar(select(TriageContentVersion).where(TriageContentVersion.source_checksum == checksum))
        if existing is not None:
            return {"status": "skipped", "version": existing.version, "checksum": checksum, "symptoms": len(existing.symptoms), "guidance": sum(len(item.guidance) for item in existing.symptoms)}

        version_name = version or f"import-{checksum[:12]}"
        # The idempotency lookup may have opened a read transaction. End it before
        # starting the atomic write transaction below.
        db.rollback()
        try:
            with db.begin():
                content_version = TriageContentVersion(version=version_name, source_filename=path.name, source_checksum=checksum)
                db.add(content_version)
                db.flush()
                for row in rows:
                    symptom = TriageSymptom(
                        content_version_id=content_version.id,
                        title_original=str(row["A"]),
                        title_search_normalized=search_normalized(str(row["A"])),
                        source_sheet=sheet_name,
                        source_row=int(row["source_row"]),
                    )
                    db.add(symptom)
                    db.flush()
                    for display_order, (column, severity) in enumerate(SEVERITIES, start=1):
                        original = str(row.get(column, ""))
                        provided = bool(original.strip())
                        db.add(
                            TriageGuidance(
                                symptom_id=symptom.id,
                                severity=severity,
                                guidance_original=original if provided else None,
                                availability_status=TriageGuidanceAvailability.provided if provided else TriageGuidanceAvailability.missing_review,
                                source_cell=f"{column}{row['source_row']}",
                                display_order=display_order,
                            )
                        )
                seed_questions(db)
        except Exception:
            db.rollback()
            raise

        return {
            "status": "imported",
            "version": version_name,
            "checksum": checksum,
            "symptoms": len(rows),
            "guidance": len(rows) * 3,
            "green": sum(bool(str(row.get("B", "")).strip()) for row in rows),
            "yellow": sum(bool(str(row.get("C", "")).strip()) for row in rows),
            "red": sum(bool(str(row.get("D", "")).strip()) for row in rows),
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="Import an approved Petora triage workbook")
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--version", default=None)
    args = parser.parse_args()
    report = import_workbook(args.workbook, args.version)
    missing = {severity: report["symptoms"] - report.get(severity, 0) for severity in ("green", "yellow", "red")} if report["status"] == "imported" else None
    print(f"Status: {report['status']}")
    print(f"Content version: {report['version']}")
    print(f"Workbook SHA-256: {report['checksum']}")
    print(f"Symptoms: {report['symptoms']}")
    print(f"Guidance records: {report['guidance']}")
    if missing is not None:
        print(f"Populated green/yellow/red: {report['green']}/{report['yellow']}/{report['red']}")
        print(f"Missing green/yellow/red: {missing['green']}/{missing['yellow']}/{missing['red']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
