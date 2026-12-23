"""Shared pieces for crispy forms. Each form builds its own Layout, as in the project's form pattern."""

from crispy_forms.layout import Submit
from django.utils.translation import gettext_lazy as _


def save_button(label=None, css_class="btn btn-success"):
    """The submit button of a form. The default label "Save" is translated (Tetun: "Rai")."""
    return Submit("save", label or _("Save"), css_class=css_class)
