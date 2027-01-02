from django import forms
from django.contrib.admin.widgets import AutocompleteMixin
from django.urls import reverse


class SemanticAutocompleteMixin(AutocompleteMixin):
    """Render data attributes for Semantic UI's remote dropdowns."""

    template_name = "semantic_forms/forms/widgets/chooser.html"

    def get_url(self):
        # Resolve against the target because an inline can have no admin of its own.
        model = self.field.remote_field.model
        if self.admin_site.is_registered(model):
            related_admin = self.admin_site.get_model_admin(model)
            if name := getattr(related_admin, "semantic_autocomplete_url_name", None):
                return reverse(f"{self.admin_site.name}:{name}")
        return super().get_url()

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
