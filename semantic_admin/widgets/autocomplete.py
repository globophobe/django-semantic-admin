from django import forms
from django.contrib.admin.widgets import AutocompleteMixin


class SemanticAutocompleteMixin(AutocompleteMixin):
    """Render data attributes for Semantic UI's remote dropdowns."""

    template_name = "semantic_forms/forms/widgets/chooser.html"

    @property
    def media(self) -> forms.Media:
        """The admin base template already loads semanticWidgets.js."""
        return forms.Media()


class SemanticAutocompleteSelect(  # type: ignore
    SemanticAutocompleteMixin, forms.Select
):
    """Semantic autocomplete select."""

    template_name = "semantic_forms/forms/widgets/select.html"


class SemanticAutocompleteSelectMultiple(  # type: ignore
    SemanticAutocompleteMixin, forms.SelectMultiple
):
    """Semantic autocomplete select multiple."""

    template_name = "semantic_forms/forms/widgets/select.html"
