"""Shared pieces for crispy forms. Each form builds its own Layout, as in the project's form pattern."""

from crispy_forms.layout import HTML, Submit
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _


def form_footer(label=None, cancel=True):
    """Save (and optionally Cancel) buttons at the bottom of a form.

    Cancel goes back in the browser history, so it returns to the page the user came from.
    Inline forms on list pages pass cancel=False: there is no earlier page to return to.
    """
    buttons = format_html(
        '<button class="btn btn-sm btn-info" type="submit" name="save">{} <i class="fa fa-save"></i></button>',
        label or _("Save"),
    )
    if cancel:
        buttons += format_html(
            ' <button class="btn btn-sm btn-secondary" type="button" onclick="window.history.back()">'
            '<i class="fa fa-times"></i> {}</button>',
            _("Cancel"),
        )
    return HTML(format_html('<div class="form-group text-right">{}</div>', buttons))


def login_button():
    """Full-width sign-in button for the login page, which has no Cancel."""
    return Submit("login", _("Log in"), css_class="btn btn-primary btn-block")
