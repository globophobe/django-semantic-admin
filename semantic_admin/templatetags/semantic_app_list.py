from urllib.parse import unquote, urlsplit

from django import template
from django.conf import settings
from django.contrib import admin
from django.contrib.admin import AdminSite
from django.urls import resolve, reverse

register = template.Library()


def _app_for_path(apps, path):
    """A custom admin site can group models under a different app label."""
    match = None
    longest = 0
    for app in apps:
        for model in app["models"]:
            if not (url := model.get("admin_url")):
                continue
            parts = urlsplit(str(url))
            if parts.scheme or parts.netloc:
                continue
            prefix = unquote(parts.path).rstrip("/")
            if len(prefix) > longest and (
                path == prefix or path.startswith(prefix + "/")
            ):
                match = app["app_label"]
                longest = len(prefix)
    return match


def _set_active_app(apps, current_app):
    has_active = False
    for app in apps:
        app["is_active"] = app["app_label"] == current_app
        has_active = has_active or app["is_active"]
    if len(apps) and not has_active:
        apps[0]["is_active"] = True
    return apps


def get_semantic_app_list(app_list, current_app, path=None):
    semantic_app_list = getattr(settings, "SEMANTIC_APP_LIST", None)
    if semantic_app_list:
        apps = []
        for semantic_app in semantic_app_list:
            for app in app_list:
                semantic_app_label = semantic_app.get("app_label", None)
                is_semantic_app = (
                    isinstance(semantic_app_label, str)
                    and semantic_app_label == app["app_label"]
                )
                if is_semantic_app:
                    semantic_models = semantic_app.get("models", None)
                    if isinstance(semantic_models, list):
                        models = []
                        for semantic_model in semantic_models:
                            semantic_object_name = semantic_model.get(
                                "object_name", None
                            )
                            if isinstance(semantic_object_name, str):
                                for model in app["models"]:
                                    if semantic_object_name == model["object_name"]:
                                        models.append(model)
                        app["models"] = models
                    apps.append(app)
        app_list = apps
    if path:
        current_app = _app_for_path(app_list, path) or current_app
    return _set_active_app(app_list, current_app)


def get_app_label(resolver_match):
    if "app_label" in resolver_match.kwargs:
        return resolver_match.kwargs.get("app_label")
    else:
        # Reconstruct from url_name.
        url_name = resolver_match.url_name or ""
        # Exclude model and action.
        parts = url_name.split("_")[:-2]
        # Return parts.
        return "_".join(parts)


@register.simple_tag(takes_context=True)
def get_app_list(context):
    request = context["request"]
    resolver_match = resolve(request.path_info)
    admin_name = resolver_match.namespace
    current_app = get_app_label(resolver_match)
    admin_site = get_admin_site(admin_name)
    app_list = admin_site.get_app_list(request)
    return get_semantic_app_list(app_list, current_app, request.path)


def get_admin_site(current_app):
    try:
        resolver_match = resolve(reverse(f"{current_app}:index"))
        admin_site = getattr(resolver_match.func, "admin_site", None)
        if isinstance(admin_site, AdminSite):
            return admin_site
        for func_closure in getattr(resolver_match.func, "__closure__", ()) or ():
            if isinstance(func_closure.cell_contents, AdminSite):
                return func_closure.cell_contents
    except Exception:  # noqa: BLE001
        return admin.site
    return admin.site


def get_admin_url(request, admin_site):
    try:
        url = f"{admin_site}:index"
        url = reverse(url)
    except Exception:  # noqa: BLE001
        return None
    else:
        return url


@register.simple_tag(takes_context=True)
def admin_apps(context):
    return get_app_list(context)
