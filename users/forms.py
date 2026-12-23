from crispy_forms.helper import FormHelper
from crispy_forms.layout import Column, HTML, Layout, Row, Submit
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.utils.translation import gettext_lazy as _

from main.forms import save_button


class LoginForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": _("Please enter a correct username and password."),
        "inactive": _("This account is inactive."),
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = _("Username")
        self.fields["password"].label = _("Password")
        self.fields["username"].widget.attrs["autofocus"] = True
        self.helper = FormHelper()
        self.helper.form_method = "post"
        self.helper.layout = Layout(
            Row(Column("username", css_class="form-group col-md-12 mb-0"), css_class="form-row"),
            Row(Column("password", css_class="form-group col-md-12 mb-0"), css_class="form-row"),
            # LoginView reads the page to return to from this hidden field.
            HTML('<input type="hidden" name="next" value="{{ next|default:\'\' }}">'),
            Submit("login", _("Log in"), css_class="btn btn-primary btn-block"),
        )


class SMECPasswordChangeForm(PasswordChangeForm):
    """Django's change-password form with the same layout as the other forms."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = "post"
        self.helper.layout = Layout(
            Row(Column("old_password", css_class="form-group col-md-12 mb-0"), css_class="form-row"),
            Row(Column("new_password1", css_class="form-group col-md-6 mb-0"),
                Column("new_password2", css_class="form-group col-md-6 mb-0"), css_class="form-row"),
            save_button(),
        )
