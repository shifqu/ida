"""Views that belong to no app."""

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import (
    login_not_required,  # type: ignore[reportAttributeAccessIssue]
    permission_required,
)
from django.db import DatabaseError
from django.http import HttpResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from django.views.static import serve

# Invoices and company logos. LoginRequiredMiddleware sends anonymous visitors to the login page first.
media = permission_required("invoices.view_invoice", raise_exception=True)(serve)


@require_GET
@login_not_required
@never_cache
def healthz(_request):
    """Tell the platform whether IDA answers and can read its database."""
    try:
        get_user_model().objects.exists()
    except DatabaseError:
        return HttpResponse("unavailable\n", status=503, content_type="text/plain")
    return HttpResponse("ok\n", content_type="text/plain")
