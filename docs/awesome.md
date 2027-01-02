Awesome optional features
-------------------------

<ol><li>Optional integration with <a href="https://github.com/carltongibson/django-filter">django-filter</a>:</li></ol>

<img src="https://raw.githubusercontent.com/globophobe/django-semantic-admin/master/docs/screenshots/django-filter.png" width="335" alt="django-filter" />

To enable this awesome feature, add `filterset_class` to your Django admin:

```python
from semantic_forms.filters import SemanticFilterSet


class DemoFilter(SemanticFilterSet):
    class Meta:
        model = Demo
        fields = ("demo_field",)


class DemoAdmin(SemanticModelAdmin):
    filterset_class = DemoFilter
```

<ol start="2"><li>HTML preview in Django `autocomplete_fields`:</li></ol>

<img src="https://raw.githubusercontent.com/globophobe/django-semantic-admin/master/docs/screenshots/html5-autocomplete.png" width="670" alt="html5-autocomplete" />

Register the related model with `SemanticModelAdmin` and build its preview with `format_html()`.

```python
from django.db import models
from django.utils.html import format_html


class DemoModel(models.Model):
    image = models.ImageField()

    @property
    def semantic_autocomplete(self):
        return format_html('<img src="{}" alt=""> {}', self.image.url, self)
```
