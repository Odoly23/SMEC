// SMEC front-end helpers. Keep JavaScript minimal; Bootstrap handles most behavior.
// gettext() is provided by the Django JavaScript catalog loaded at /jsi18n/ before this file,
// so these strings follow the active language (Tetun by default).
(function () {
  "use strict";

  window.SMEC_MESSAGES = {
    loading: gettext("Loading…"),
    genericError: gettext("Something went wrong. Please try again."),
  };
})();
