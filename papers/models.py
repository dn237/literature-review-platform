from django.db import models
from .dedup import normalize_doi, normalize_title


class Paper(models.Model):
    title = models.CharField(max_length=500)
    authors = models.CharField(max_length=300)
    year = models.PositiveIntegerField()
    journal = models.CharField(max_length=300, blank=True)
    doi = models.CharField(max_length=150, blank=True)

    normalized_title = models.CharField(max_length=500, blank=True, db_index=True)
    normalized_doi = models.CharField(max_length=150, blank=True, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.normalized_title = normalize_title(self.title)
        self.normalized_doi = normalize_doi(self.doi)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.year})"