import re


def normalize_title(text: str) -> str:
    if not text:
        return ''
    return re.sub(r'[^a-z0-9]', '', text.lower())[:500]


def normalize_doi(doi: str) -> str:
    if not doi:
        return ''
    cleaned = doi.strip().lower()
    cleaned = re.sub(r'^https?://(dx\.)?doi\.org/', '', cleaned)
    cleaned = re.sub(r'^doi:\s*', '', cleaned)
    return cleaned.strip()


def find_duplicate_paper(title: str, year=None, doi: str = '', exclude_pk=None):
    """
    Returns (matched_paper, reason) if a duplicate exists, else (None, None).
    """
    from .models import Paper

    norm_doi = normalize_doi(doi)
    norm_title = normalize_title(title)

    qs = Paper.objects.all()
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)

    if norm_doi:
        match = qs.filter(normalized_doi=norm_doi).first()
        if match:
            return match, 'normalized DOI'

    if norm_title and year:
        match = qs.filter(normalized_title=norm_title, year=year).first()
        if match:
            return match, 'normalized title + year'

    return None, None