import json

from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from pdf.controllers.comparison.comparison_service import run_comparison
from pdf.forms import PdfCompareForm, PdfExclusionForm
from pdf.models import PdfRequestLog


class PdfCompareApiView(APIView):
    """
    Compare two PDF files from an API call (e.g. a Selenium test).
    Any authenticated user can call it, no specific permission is required.

    POST multipart/form-data: 'reference' (PDF), 'file' (PDF), 'model', optional 'instructions',
    optional 'exclusions' (JSON {"elements": [{bloc, position, nom, perimetre, type, valeur}]}, used by azure_ocr only)
    """

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]

    def post(self, request):
        # input names differ from the GUI, but validation rules must be the same
        form = PdfCompareForm(
            {
                'model': request.data.get('model', ''),
                'user_prompt': request.data.get('instructions', ''),
            },
            {
                'pdf_file_1': request.FILES.get('reference'),
                'pdf_file_2': request.FILES.get('file'),
            },
        )
        form_valid = form.is_valid()
        errors = self._map_errors(form.errors.get_json_data()) if not form_valid else {}
        exclusions, exclusion_errors = self._parse_exclusions(request.data.get('exclusions'))
        if exclusion_errors:
            errors['exclusions'] = exclusion_errors
        if errors:
            return Response({'errors': errors}, status=400)

        try:
            result, duration = run_comparison(
                request.user,
                PdfRequestLog.ORIGIN_API,
                form.cleaned_data['model'],
                form.cleaned_data['pdf_file_1'],
                form.cleaned_data['pdf_file_2'],
                form.cleaned_data['user_prompt'],
                exclusions=exclusions,
            )
        except Exception as e:
            return Response({'error': f'Error occured during comparison : {e}'}, status=500)

        return Response({
            'differences': [
                {
                    'location': difference.get('location'),
                    'details': difference.get('details'),
                    'page': difference.get('page'),
                }
                for difference in result['differences']
            ],
            'duration': duration,
        })

    @staticmethod
    def _parse_exclusions(raw):
        """
        Validate the optional 'exclusions' JSON ({"elements": [...]}) with the same rules as the GUI.
        :return: (exclusions or None, list of error messages)
        """
        if not raw:
            return None, []
        try:
            content = json.loads(raw)
        except (TypeError, ValueError):
            return None, ['Exclusions must be valid JSON']
        elements = content.get('elements') if isinstance(content, dict) else None
        if not isinstance(elements, list):
            return None, ["Exclusions must be an object with an 'elements' list"]

        errors = []
        cleaned = []
        for index, element in enumerate(elements, start=1):
            if not isinstance(element, dict):
                errors.append(f'Exclusion {index}: must be an object')
                continue
            exclusion_form = PdfExclusionForm({k: v for k, v in element.items() if isinstance(v, str)})
            if exclusion_form.is_valid():
                cleaned.append(exclusion_form.cleaned_data)
            else:
                for field, messages in exclusion_form.errors.get_json_data().items():
                    errors.extend(f"Exclusion {index}, {field}: {m['message']}" for m in messages)
        if errors:
            return None, errors
        return {'elements': cleaned}, []

    @staticmethod
    def _map_errors(errors):
        """Rename form fields to API parameter names"""
        names = {'pdf_file_1': 'reference', 'pdf_file_2': 'file', 'user_prompt': 'instructions', 'model': 'model'}
        return {names.get(field, field): [e['message'] for e in messages] for field, messages in errors.items()}
