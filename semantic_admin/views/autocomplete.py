from django.contrib.admin.views.autocomplete import AutocompleteJsonView
from django.db import models
from django.utils.html import conditional_escape


class SemanticAutocompleteJsonView(AutocompleteJsonView):
    """Add a preview to Django's result for the model that registered this URL."""

    def has_perm(self, request, obj=None):
        return self.model_admin.model is self.model and super().has_perm(request, obj)

    def serialize_result(self, obj: models.Model, to_field_name: str) -> dict:
        result = super().serialize_result(obj, to_field_name)
        result["name"] = conditional_escape(obj.semantic_autocomplete or result["text"])
        return result
