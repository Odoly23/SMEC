// SMEC front-end helpers. Keep JavaScript minimal; Bootstrap 4 and jQuery handle most behavior.
// gettext() comes from the Django JavaScript catalog (/jsi18n/), loaded before this file,
// so these strings follow the active language (Tetun by default).
(function () {
	"use strict";

	window.SMEC_MESSAGES = {
		loading: gettext("Loading…"),
		genericError: gettext("Something went wrong. Please try again."),
	};
})();
