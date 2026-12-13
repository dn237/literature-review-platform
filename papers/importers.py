from dataclasses import dataclass, field
from pathlib import Path
import re


TAG_LINE_RE = re.compile(r"^([A-Z0-9]{2})\s*-\s*(.*)$")
YEAR_RE = re.compile(r"\b(18\d\d|19\d\d|20\d\d|2100)\b")


@dataclass
class ImportSummary:
    created: int = 0
    duplicates: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)


def clean_text_field(value: str | None) -> str:
    """Collapses internal whitespace/newlines and trims outer spaces."""
    if not value:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def clean_doi_value(raw_doi: str | None) -> str:
    """Cleans common DOI prefixes, brackets, and extra whitespace."""
    doi = clean_text_field(raw_doi)
    if not doi:
        return ""
    if doi.startswith("[") and doi.endswith("]"):
        doi = doi[1:-1].strip()
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", doi, flags=re.IGNORECASE)
    return doi.strip().rstrip(".,;")


def extract_year_value(raw_year: str | None) -> int | None:
    """Extracts a plausible 4-digit year from fields like '2020' or '2020/05/01'."""
    text = clean_text_field(raw_year)
    if not text:
        return None
    match = YEAR_RE.search(text)
    if not match:
        return None
    year = int(match.group(1))
    return year if 1800 <= year <= 2100 else None


def _finalize_record(current: dict, authors: list[str]) -> dict | None:
    """Converts a raw accumulated RIS block into a cleaned record dict."""
    if not current and not authors:
        return None

    title = clean_text_field(current.get("title"))
    year = current.get("year")
    cleaned_authors = [clean_text_field(a) for a in authors if clean_text_field(a)]
    authors_str = "; ".join(cleaned_authors) if cleaned_authors else "Unknown"
    journal = clean_text_field(current.get("journal"))
    doi = clean_doi_value(current.get("doi"))

    return {
        "title": title,
        "authors": authors_str,
        "year": year,
        "journal": journal,
        "doi": doi,
    }


def parse_ris_records(ris_text: str) -> list[dict]:
    """
    Parses RIS text into cleaned record dicts across common tag/spacing/line-wrap variations.
    """
    records: list[dict] = []
    current: dict = {}
    current_authors: list[str] = []
    last_target: tuple[str, str] | None = None  # ('field', key) or ('author', '')

    cleaned_text = ris_text.lstrip("\ufeff")

    for raw_line in cleaned_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        match = TAG_LINE_RE.match(line)
        if match:
            tag = match.group(1).upper()
            val = clean_text_field(match.group(2))
            last_target = None

            if tag == "TY":
                if current or current_authors:
                    finalized = _finalize_record(current, current_authors)
                    if finalized:
                        records.append(finalized)
                current = {}
                current_authors = []
            elif tag in ("TI", "T1", "ST"):
                if val and not current.get("title"):
                    current["title"] = val
                    last_target = ("field", "title")
            elif tag in ("AU", "A1"):
                if val:
                    current_authors.append(val)
                    last_target = ("author", "")
            elif tag in ("PY", "Y1", "DA"):
                if val and "year" not in current:
                    parsed_year = extract_year_value(val)
                    if parsed_year is not None:
                        current["year"] = parsed_year
            elif tag in ("JO", "T2", "JA"):
                if val and not current.get("journal"):
                    current["journal"] = val
                    last_target = ("field", "journal")
            elif tag == "DO":
                if val and not current.get("doi"):
                    current["doi"] = val
                    last_target = ("field", "doi")
            elif tag == "ER":
                finalized = _finalize_record(current, current_authors)
                if finalized:
                    records.append(finalized)
                current = {}
                current_authors = []
                last_target = None
        else:
            # Continuation line for wrapped fields/authors
            if last_target is not None:
                kind, key = last_target
                if kind == "field" and key in current:
                    current[key] = clean_text_field(f"{current[key]} {line}")
                elif kind == "author" and current_authors:
                    current_authors[-1] = clean_text_field(f"{current_authors[-1]} {line}")

    # Flush trailing record if file didn't end with ER -
    if current or current_authors:
        finalized = _finalize_record(current, current_authors)
        if finalized:
            records.append(finalized)

    return records


def import_records(records: list[dict]) -> ImportSummary:
    """Deduplicates and saves cleaned records into Paper."""
    from .dedup import find_duplicate_paper
    from .models import Paper

    summary = ImportSummary()

    for idx, rec in enumerate(records, start=1):
        title = clean_text_field(rec.get("title"))
        authors = clean_text_field(rec.get("authors")) or "Unknown"
        year = rec.get("year")
        journal = clean_text_field(rec.get("journal"))
        doi = clean_doi_value(rec.get("doi"))

        if not title or year is None:
            summary.skipped += 1
            summary.errors.append(f"Record #{idx}: missing title or valid 4-digit year.")
            continue

        duplicate, _reason = find_duplicate_paper(title=title, year=year, doi=doi)
        if duplicate:
            summary.duplicates += 1
            continue

        paper = Paper(
            title=title,
            authors=authors,
            year=int(year),
            journal=journal,
            doi=doi,
        )
        paper.save()
        summary.created += 1

    return summary


def import_ris_text(ris_text: str) -> ImportSummary:
    """Parses RIS text and imports resulting records."""
    return import_records(parse_ris_records(ris_text))


def import_reference_file(filename: str, content: str) -> ImportSummary:
    """Routes reference files by extension (.ris and .txt RIS exports supported now)."""
    ext = Path(filename).suffix.lower()
    if ext in (".ris", ".txt"):
        return import_ris_text(content)

    summary = ImportSummary()
    summary.errors.append(
        f"Unsupported file format '{ext or 'none'}'. Currently supporting .ris and .txt."
    )
    return summary