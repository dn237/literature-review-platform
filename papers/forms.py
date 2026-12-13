from django import forms
from .dedup import find_duplicate_paper
from .models import Paper


class PaperForm(forms.ModelForm):
    class Meta:
        model = Paper
        fields = ['title', 'authors', 'year', 'journal', 'doi']

    def clean_title(self):
        title = (self.cleaned_data.get('title') or '').strip()
        if not title:
            raise forms.ValidationError('Title cannot be blank.')
        return title

    def clean_year(self):
        year = self.cleaned_data.get('year')
        if year is not None and (year < 1800 or year > 2100):
            raise forms.ValidationError('Please enter a valid 4-digit publication year.')
        return year

    def clean_doi(self):
        doi = (self.cleaned_data.get('doi') or '').strip()
        if doi.startswith('[') and doi.endswith(']'):
            doi = doi[1:-1].strip()
        return doi

    def clean(self):
        cleaned_data = super().clean()
        title = cleaned_data.get('title', '')
        year = cleaned_data.get('year')
        doi = cleaned_data.get('doi', '')

        duplicate, reason = find_duplicate_paper(
            title=title,
            year=year,
            doi=doi,
            exclude_pk=self.instance.pk,
        )
        if duplicate:
            raise forms.ValidationError(
                f'Duplicate detected ({reason}): matches "{duplicate.title}" ({duplicate.year}).'
            )

        return cleaned_data


class RisUploadForm(forms.Form):
    ris_file = forms.FileField(
        label="RIS File",
        help_text="Upload a .ris or .txt export file.",
    )

def clean_ris_file(self):
        uploaded = self.cleaned_data.get("ris_file")
        if not uploaded:
            raise forms.ValidationError("Please choose a .ris or .txt file before uploading.")
        if not uploaded.name.lower().endswith((".ris", ".txt")):
            raise forms.ValidationError("Please upload a .ris or .txt file.")
        return uploaded

    