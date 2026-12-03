from django import forms
from django.forms import formset_factory


class PdfExclusionForm(forms.Form):
    bloc = forms.CharField(
        label='Bloc', required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'title': "Le bloc de texte où se trouve l'exclusion. Ex: bloc adresse"})
    )
    position = forms.CharField(
        label='Position', required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'title': 'La position dans le document: ex: en-tête, corps, ...'})
    )
    nom = forms.CharField(label='Nom', required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    perimetre = forms.ChoiceField(
        label='Périmètre', choices=[('complet', 'complet'), ('partiel', 'partiel')],
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    type = forms.ChoiceField(
        label='Type', choices=[('', '---------'), ('regex', 'regex'), ('date', 'date'), ('texte', 'texte')],
        widget=forms.Select(attrs={'class': 'form-select', 'title': 'Le type de donnée à exclure'})
    )
    valeur = forms.CharField(
        label='Valeur', required=False, strip=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'title': "Si spécifié, permet par exemple de donner l'expression régulière à utiliser"})
    )


PdfExclusionFormSet = formset_factory(PdfExclusionForm, extra=0, can_delete=True)


class PdfCompareForm(forms.Form):
    pdf_file_1 = forms.FileField(
        label='First PDF file',
        help_text='Select first PDF to compare',
        widget=forms.FileInput(attrs={'accept': 'application/pdf', 'class': 'form-control'})
    )
    pdf_file_2 = forms.FileField(
        label='Second PDF file',
        help_text='Select second PDF to compare',
        widget=forms.FileInput(attrs={'accept': 'application/pdf', 'class': 'form-control'})
    )

    model = forms.ChoiceField(
        label='Model to use',
        help_text='Select model to use for comparison',
        choices=[
            ('azure_ocr', 'Azure document comparator'),
            ('mistral_doc', 'Mistral Document annotation'),
             ('stub', 'Stub (for tests only)')
        ]
    )

    user_prompt = forms.CharField(
        label='Additional instructions',
        required=False,
        help_text='Some information to give to model. E.g: exclude some differences, things to avoid, ... This will be added to request',
        widget=forms.Textarea
    )

    def clean_pdf_file_1(self):
        return self._check_pdf(self.cleaned_data.get('pdf_file_1'))

    def clean_pdf_file_2(self):
        return self._check_pdf(self.cleaned_data.get('pdf_file_2'))

    @staticmethod
    def _check_pdf(f):
        """Check extension and content signature ('%PDF-' header, allowed in the first 1024 bytes)"""
        if not f:
            return f
        if not f.name.lower().endswith('.pdf'):
            raise forms.ValidationError('File must be PDF.')
        f.seek(0)
        header = f.read(1024)
        f.seek(0)
        if b'%PDF-' not in header:
            raise forms.ValidationError('File content is not a PDF.')
        return f
