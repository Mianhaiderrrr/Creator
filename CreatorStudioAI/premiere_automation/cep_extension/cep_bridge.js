(function () {
  "use strict";
  // Small local wrapper around the CEP host bridge. No network or Node access is enabled.
  window.CreatorStudioCEP = {
    openFullStudio: function () {
      var cep = window.cep;
      if (cep && cep.util && typeof cep.util.openURLInDefaultBrowser === "function") {
        cep.util.openURLInDefaultBrowser("http://127.0.0.1:5173");
        return true;
      }
      return false;
    },
    evalScript: function (script, callback) {
      var cep = window.__adobe_cep__;
      if (!cep || typeof cep.evalScript !== "function") {
        if (callback) callback("CEP host bridge unavailable. Open this panel inside Premiere Pro.");
        return;
      }
      cep.evalScript(script, callback || function () {});
    }
  };
}());
