(function () {
  "use strict";
  // Small local wrapper around the CEP host bridge. No network or Node access is enabled.
  window.CreatorStudioCEP = {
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
