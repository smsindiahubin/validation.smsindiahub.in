from django.urls import path

from apps.templates.views import (
    TemplateDetailView,
    TemplateListCreateView,
    TemplatePreviewView,
)

urlpatterns = [
    path("", TemplateListCreateView.as_view(), name="template-list-create"),
    path("<uuid:template_id>/", TemplateDetailView.as_view(), name="template-detail"),
    path("preview/", TemplatePreviewView.as_view(), name="template-preview"),
]
