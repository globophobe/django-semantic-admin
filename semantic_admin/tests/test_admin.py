from datetime import date
from unittest import skipUnless
from unittest.mock import patch

from demo_app.models import Person, Picture
from django import VERSION
from django.contrib import admin as django_admin
from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordChangeForm
from django.forms import Form, MultipleChoiceField, SplitDateTimeField
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase
from django.test.html import parse_html
from django.urls import reverse
from django.utils import timezone
from semantic_forms.filters import (
    SemanticAllValuesFilter,
    SemanticMultipleAllValuesFilter,
)
from semantic_forms.widgets import SemanticCheckboxInput, SemanticDateTimeInput

from semantic_admin import SemanticStackedInline, SemanticTabularInline
from semantic_admin.auth.forms import SemanticAdminSitePasswordChangeForm
from semantic_admin.tests.app.filters import EventFilter
from semantic_admin.tests.app.models import Category, Event, EventNote
from semantic_admin.utils import get_javascript_catalog_url
from semantic_admin.widgets import SemanticChangelistCheckboxInput


def elements(node, tag=None, **attrs):
    if isinstance(node, str):
        return
    if (tag is None or node.name == tag) and all(
        attr in node.attributes for attr in attrs.items()
    ):
        yield node
    for child in node.children:
        yield from elements(child, tag, **attrs)


class EventNoteInline(SemanticTabularInline):
    model = EventNote
    fields = ("label",)
    extra = 0


class EventNoteStackedInline(SemanticStackedInline):
    model = EventNote
    fields = ("label",)
    extra = 0


class AdminMediaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="password",
        )
        cls.category = Category.objects.create(name="Conference")
        cls.event = Event.objects.create(
            category=cls.category,
            name="Launch Day",
            when=timezone.now(),
            is_active=True,
        )
        EventNote.objects.create(event=cls.event, label="Checklist")

    def setUp(self):
        super().setUp()
        self.admin_site = AdminSite()
        self.request_factory = RequestFactory()
        self.client.force_login(self.user)

    def assert_admin_jquery_bootstrap_once(self, response):
        content = response.content.decode()

        jquery_count = content.count("admin/js/vendor/jquery/jquery.js")
        jquery_count += content.count("admin/js/vendor/jquery/jquery.min.js")

        self.assertEqual(jquery_count, 1)
        self.assertEqual(content.count("admin/js/jquery.init.js"), 1)
        self.assertNotIn("ajax.googleapis.com/ajax/libs/jquery", content)

    def assert_javascript_catalog_once(self, response):
        content = response.content.decode()
        catalog_url = get_javascript_catalog_url()

        self.assertIsNotNone(catalog_url)
        self.assertEqual(content.count(f'src="{catalog_url}"'), 1)

    def test_login_form_uses_semantic_admin_auth_form_validation(self):
        self.client.logout()

        response = self.client.get(reverse("admin:login"))
        content = response.content.decode()

        self.assertRegex(content, r'<form class="ui form"[^>]*>')
        self.assertNotIn("novalidate", content)
        self.assertNotRegex(
            content, r"<(?:input|select|textarea)[^>]*\srequired(?:[=>\s]|$)"
        )

    def test_login_field_errors_use_semantic_markup(self):
        self.client.logout()

        response = self.client.post(
            reverse("admin:login"),
            {"username": "", "password": ""},
        )
        content = response.content.decode()

        self.assertEqual(response.status_code, 200)
        self.assertIn("ui error message", content)
        self.assertIn("field error", content)
        self.assertIn('<ul class="ui bulleted list semantic-error-list">', content)
        self.assertIn('<li class="item">This field is required.</li>', content)
        self.assertNotIn("errorlist", content)

    def test_person_form_uses_semantic_autocomplete_for_friends_and_inline_pictures(
        self,
    ):
        response = self.client.get(reverse("admin:demo_app_person_add"))

        self.assertContains(response, 'data-field-name="friends"')
        self.assertContains(response, 'data-field-name="picture"')
        self.assertContains(response, "semantic_admin/semanticWidgets.js", count=1)
        self.assertNotContains(response, "admin/js/autocomplete.js")

    def autocomplete_request(self, field):
        response = self.client.get(reverse("admin:demo_app_person_add"))
        page = parse_html(response.content.decode())
        (select,) = elements(page, "select", **{"data-field-name": field})
        attrs = dict(select.attributes)
        return attrs["data-ajax--url"], {
            "app_label": attrs["data-app-label"],
            "model_name": attrs["data-model-name"],
            "field_name": attrs["data-field-name"],
        }

    def test_picture_inline_autocomplete_returns_html_and_preserves_view_checks(self):
        person = Person.objects.create(name="Alex", birthday=date(1990, 1, 1))
        picture = Picture.objects.create(person=person, date_and_time=timezone.now())
        picture.tags.add("Canyon")
        url, params = self.autocomplete_request("picture")
        params["term"] = "Canyon"
        with patch.object(Picture, "url", "/media/canyon.jpg"):
            response = self.client.get(url, params).json()
        (result,) = response["results"]
        self.assertEqual(result["id"], str(picture.pk))
        self.assertEqual(result["text"], "Canyon")
        self.assertIn('src="/media/canyon.jpg"', result["name"])
        self.assertEqual(response["pagination"], {"more": False})

        with patch.object(Picture, "semantic_autocomplete", "River <Canyon>"):
            (plain,) = self.client.get(url, params).json()["results"]
        self.assertEqual(plain["name"], "River &lt;Canyon&gt;")

        picture_admin = django_admin.site.get_model_admin(Picture)
        with patch.object(picture_admin, "has_view_permission", return_value=False):
            self.assertEqual(self.client.get(url, params).status_code, 403)

    def test_plain_autocomplete_keeps_site_endpoint_and_cannot_use_picture_url(self):
        url, params = self.autocomplete_request("friends")
        self.assertEqual(url, reverse("admin:autocomplete"))
        preview_url, _ = self.autocomplete_request("picture")
        self.assertEqual(self.client.get(preview_url, params).status_code, 403)

    def test_inline_delete_field_includes_semantic_checkbox_media(self):
        request = self.request_factory.get("/")
        request.user = self.user

        inline = EventNoteInline(Event, self.admin_site)
        formset_class = inline.get_formset(request, self.event)
        formset = formset_class(instance=self.event)

        self.assertIn("semantic_forms/semanticCheckbox.js", formset.media._js)

    def test_stacked_inline_delete_field_includes_semantic_checkbox_media(self):
        request = self.request_factory.get("/")
        request.user = self.user

        inline = EventNoteStackedInline(Event, self.admin_site)
        formset_class = inline.get_formset(request, self.event)
        formset = formset_class(instance=self.event)

        self.assertIn("semantic_forms/semanticCheckbox.js", formset.media._js)

    def get_event_page(self, view, params=None):
        url = reverse(f"admin:semantic_admin_tests_event_{view}", args=[self.event.pk])
        response = self.client.get(url, params)
        self.assertEqual(response.status_code, 200)
        page = parse_html(response.content.decode())
        ids = [
            value
            for node in elements(page)
            for key, value in node.attributes
            if key == "id"
        ]
        self.assertCountEqual(ids, set(ids))
        return page

    def test_change_form_contains_save_button_and_popup_state(self):
        for popup in (False, True):
            with self.subTest(popup=popup):
                page = self.get_event_page("change", {"_popup": "1"} if popup else {})
                (form,) = elements(page, "form", id="event_form")
                (save,) = elements(form, "button", type="submit", name="_save")
                self.assertEqual(save.children, ["Save"])
                fields = elements(form, "input", name="_popup")
                self.assertEqual(
                    [dict(field.attributes)["value"] for field in fields],
                    ["1"] if popup else [],
                )

    @skipUnless(VERSION >= (6, 1), "Django 6.1 added popup option groups")
    def test_related_popup_keeps_the_source_model_for_grouped_options(self):
        page = self.get_event_page("change")
        (add,) = elements(page, "a", id="add_id_category")
        popup = self.client.get(dict(add.attributes)["href"])
        (form,) = elements(
            parse_html(popup.content.decode()), "form", id="category_form"
        )
        (source,) = elements(form, "input", name="_source_model", type="hidden")
        self.assertEqual(dict(source.attributes)["value"], Event._meta.label_lower)

    def test_empty_history_message_appears_in_page_content(self):
        page = self.get_event_page("history")
        (content,) = elements(page, "div", id="content-main")
        self.assertIn("doesn’t have a change history", next(elements(content, "p")))

    def test_change_form_uses_django_admin_jquery_once(self):
        response = self.client.get(
            reverse("admin:semantic_admin_tests_event_change", args=(self.event.pk,))
        )

        self.assert_admin_jquery_bootstrap_once(response)
        self.assert_javascript_catalog_once(response)

    def test_password_change_uses_semantic_breadcrumbs(self):
        request = self.request_factory.get("/")
        request.user = self.user

        content = render_to_string(
            "registration/password_change_form.html",
            request=request,
        )

        self.assertIn('class="ui large breadcrumb"', content)
        self.assertIn('class="right chevron icon divider"', content)
        self.assertIn("novalidate", content)
        self.assertNotIn('class="breadcrumbs"', content)

    def test_password_change_form_disables_native_required_attrs(self):
        request = self.request_factory.get("/")
        request.user = self.user
        form = SemanticAdminSitePasswordChangeForm(user=self.user)

        content = render_to_string(
            "registration/password_change_form.html",
            {"form": form},
            request=request,
        )

        self.assertIn("novalidate", content)
        self.assertNotRegex(
            content,
            r"<(?:input|select|textarea)[^>]*\srequired(?:[=>\s]|$)",
        )

    def test_password_change_errors_use_semantic_message(self):
        request = self.request_factory.get("/")
        request.user = self.user
        form = PasswordChangeForm(
            user=self.user,
            data={
                "old_password": "wrong",
                "new_password1": "new-password-123",
                "new_password2": "different-password-123",
            },
        )
        self.assertFalse(form.is_valid())

        content = render_to_string(
            "registration/password_change_form.html",
            {"form": form},
            request=request,
        )

        self.assertIn('class="ui error message"', content)
        self.assertIn("novalidate", content)
        self.assertIn('class="field field-old-password error"', content)
        self.assertIn('class="field field-new-password2 error"', content)
        self.assertIn('class="ui bulleted list semantic-error-list"', content)
        self.assertNotIn('class="errornote"', content)

    def test_logged_out_uses_login_style_card(self):
        request = self.request_factory.get("/")
        request.user = self.user

        content = render_to_string(
            "registration/logged_out.html",
            {"title": "Logged out"},
            request=request,
        )

        self.assertIn('id="logged-out"', content)
        self.assertIn('class="ui centered card"', content)
        self.assertIn("Log in again", content)
        self.assertIn('class="password-reset-link"', content)

    def test_change_form_keeps_non_addable_inline_with_existing_rows(self):
        response = self.client.get(
            reverse("admin:semantic_admin_tests_event_change", args=(self.event.pk,))
        )

        self.assertContains(response, 'id="notes-group"')

    def test_add_view_hides_empty_non_addable_inline_group(self):
        response = self.client.get(reverse("admin:semantic_admin_tests_event_add"))

        self.assertNotContains(response, 'id="notes-group"')

    def test_delete_confirmation_uses_django_admin_jquery_once(self):
        response = self.client.get(
            reverse("admin:semantic_admin_tests_event_delete", args=(self.event.pk,))
        )

        self.assert_admin_jquery_bootstrap_once(response)

    def test_change_list_uses_django_admin_jquery_once(self):
        response = self.client.get(
            reverse("admin:semantic_admin_tests_event_changelist")
        )

        self.assert_admin_jquery_bootstrap_once(response)
        self.assert_javascript_catalog_once(response)

    def test_changelist_actions_keep_equal_width_select_group(self):
        response = self.client.get(
            reverse("admin:semantic_admin_tests_event_changelist")
        )
        content = response.content.decode()

        self.assertIn('class="actions inline equal width fields"', content)
        self.assertIn('class="field action-select-field"', content)
        self.assertIn('style="margin: 0 !important;', content)
        self.assertIn('padding: 0"', content)
        self.assertIn('class="action-label"', content)

    def test_header_object_tools_use_fixed_slots(self):
        response = self.client.get(
            reverse("admin:semantic_admin_tests_event_changelist")
        )
        content = response.content.decode()

        self.assertIn("semantic-admin-content-header", content)
        self.assertIn("ten wide field semantic-admin-title-field", content)
        self.assertEqual(
            content.count("three wide field noprint semantic-admin-object-tool-field"),
            2,
        )
        self.assertIn("addlink", content)
        self.assertNotIn("six wide field noprint", content)
        self.assertNotIn("semantic-admin-object-tool-spacer", content)

        response = self.client.get(
            reverse("admin:semantic_admin_tests_event_change", args=(self.event.pk,))
        )
        content = response.content.decode()

        self.assertEqual(
            content.count("three wide field noprint semantic-admin-object-tool-field"),
            2,
        )
        self.assertIn("historylink", content)
        self.assertNotIn(
            '<div class="three wide field" style="margin-bottom: 0;"></div>', content
        )

    def test_change_list_keeps_filterset_media_in_combined_media(self):
        response = self.client.get(
            reverse("admin:semantic_admin_tests_event_changelist")
        )

        self.assertContains(response, "semantic_forms/semanticDropdown.js")

    def test_filter_param_discovery_skips_database_choices(self):
        class SearchFilter(EventFilter):
            title = SemanticAllValuesFilter(field_name="name")
            groups = SemanticMultipleAllValuesFilter(field_name="category__name")

        other = Category.objects.create(name="Workshop")
        Event.objects.create(name="Welcome", category=other, when=timezone.now())
        url = reverse("admin:semantic_admin_tests_event_changelist")
        model_admin = django_admin.site._registry[Event]
        with patch.object(model_admin, "filterset_class", SearchFilter):
            params = {"title": "Launch Day", "groups": ["Conference", "", "Workshop"]}
            request = self.request_factory.get(url, params)
            request.GET = request.GET.copy()
            with self.assertNumQueries(0):
                model_admin.get_filterset_params(request)
            response = self.client.get(url, params)

        cl = response.context["cl"]
        self.assertEqual(
            cl.semantic_filterset_params["groups"], ["Conference", "Workshop"]
        )
        self.assertEqual(list(cl.result_list), [self.event])
        self.assertContains(response, "Welcome")

    def test_overridden_filter_field_preserves_multiple_selections(self):
        class MultiSelectFilter(SemanticAllValuesFilter):
            @property
            def field(self):
                return MultipleChoiceField(
                    label=self.label, choices=super().field.choices, required=False
                )

        class SearchFilter(EventFilter):
            titles = MultiSelectFilter(field_name="name", lookup_expr="in")

        welcome = Event.objects.create(
            name="Welcome", category=self.category, when=timezone.now()
        )
        Event.objects.create(
            name="Closing", category=self.category, when=timezone.now()
        )
        url = reverse("admin:semantic_admin_tests_event_changelist")
        model_admin = django_admin.site._registry[Event]
        with patch.object(model_admin, "filterset_class", SearchFilter):
            response = self.client.get(url, {"titles": [self.event.name, welcome.name]})

        self.assertCountEqual(response.context["cl"].result_list, [self.event, welcome])

    def test_filter_param_discovery_respects_custom_form_fields(self):
        class SearchForm(Form):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.fields["when"] = SplitDateTimeField(required=False)

        class SearchFilter(EventFilter):
            class Meta(EventFilter.Meta):
                form = SearchForm
                fields = ("category", "when")

        request = self.request_factory.get(
            "/", {"when_0": "2026-12-01", "when_1": "14:00", "p": "2"}
        )
        request.GET = request.GET.copy()
        model_admin = django_admin.site._registry[Event]
        with patch.object(model_admin, "filterset_class", SearchFilter):
            model_admin.get_filterset_params(request)

        self.assertEqual(
            request.semantic_filterset_params,
            {"when_0": "2026-12-01", "when_1": "14:00"},
        )
        self.assertEqual(request.GET.dict(), {"p": "2"})

    def test_awesomesearch_filterset_uses_four_wide_slots(self):
        response = self.client.get(
            reverse("admin:semantic_admin_tests_event_changelist")
        )
        content = response.content.decode()

        self.assertIn("semantic-admin-awesome-search-row", content)
        self.assertIn('class="four wide field"', content)
        self.assertIn("semantic-admin-awesome-search-spacer", content)
        self.assertNotIn("computer only field", content)

    def test_awesomesearch_can_hide_changelist_text_search_without_removing_search_fields(
        self,
    ):
        model_admin = django_admin.site._registry[Event]
        original = model_admin.show_search_field
        model_admin.show_search_field = False
        try:
            response = self.client.get(
                reverse("admin:semantic_admin_tests_event_changelist"),
                {"q": "does-not-match"},
            )
        finally:
            model_admin.show_search_field = original

        content = response.content.decode()

        self.assertEqual(response.status_code, 200)
        self.assertIn("Launch Day", content)
        self.assertIn('name="category"', content)
        self.assertNotIn('id="searchbar"', content)
        self.assertNotIn('name="q"', content)
        self.assertEqual(content.count("semantic-admin-awesome-search-spacer"), 2)
        self.assertEqual(model_admin.search_fields, ("name",))

    def test_change_form_uses_semantic_widgets_for_model_fields(self):
        request = self.request_factory.get("/")
        request.user = self.user
        model_admin = django_admin.site._registry[Event]

        form_class = model_admin.get_form(request, self.event)

        self.assertIsInstance(
            form_class.base_fields["when"].widget, SemanticDateTimeInput
        )
        self.assertIsInstance(
            form_class.base_fields["is_active"].widget,
            SemanticCheckboxInput,
        )

    def test_changelist_formset_uses_semantic_checkbox_widget_for_boolean_field(self):
        request = self.request_factory.get("/")
        request.user = self.user
        model_admin = django_admin.site._registry[Event]

        formset_class = model_admin.get_changelist_formset(request)

        self.assertIsInstance(
            formset_class.form.base_fields["is_active"].widget,
            SemanticChangelistCheckboxInput,
        )
