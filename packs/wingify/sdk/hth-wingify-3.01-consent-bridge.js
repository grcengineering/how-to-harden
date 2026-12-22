// =============================================================================
// HTH Wingify (VWO) Control 3.1: Gate SmartCode on Visitor Consent (Osano bridge)
// Profile Level: L1 (Crawl)
// Frameworks: NIST PT-3, SC-8; SOC 2 CC6.1, P6.1
// Source: https://howtoharden.com/guides/wingify/#31-gate-smartcode-on-visitor-consent
// Wingify consent API (state 1 = accepted, 2 = pending, 3 = declined):
//   https://help.wingify.com/hc/en-us/articles/58793817111961-Configuring-Wingify-SmartCode-for-Your-Website-s-Cookie-Consent
// Osano CMP events and consent object (fetched 2026-12-18):
//   https://developers.osano.com/cmp/javascript-api/developer-documentation-consent-javascript-api
// Prereqs: in the Wingify console enable "EnableCookie Consent" for the site
// (Code tab) and choose "Completely Block Wingify". osano.js must be the first
// script in the document; load this file after osano.js and BEFORE SmartCode.
// Browser-side script: it reads consent and tells SmartCode. It does not call
// any Wingify server API and changes no account setting.
// =============================================================================

// HTH Guide Excerpt: begin wingify-osano-consent-bridge
(function (w) {
  // Osano category that must read ACCEPT before experiments and recordings run.
  // Change to 'PERSONALIZATION' only if your privacy team classifies Wingify so.
  var CATEGORY = 'ANALYTICS';
  var ACCEPTED = 1;
  var PENDING = 2;
  var DECLINED = 3;
  // Wingify documents both namespaces; accounts created after 2026-06-14 use
  // Wingify, older SmartCode builds read VWO. Defining both is harmless.
  var NAMESPACES = ['Wingify', 'VWO'];

  NAMESPACES.forEach(function (ns) {
    w[ns] = w[ns] || {};
    w[ns].init = w[ns].init || function (state) { w[ns].consentState = state; };
  });

  function publish(state) {
    NAMESPACES.forEach(function (ns) { w[ns].init(state); });
  }

  function toState(consent) {
    // osano-cm-initialized passes undefined until the visitor has chosen.
    if (!consent) { return PENDING; }
    return consent[CATEGORY] === 'ACCEPT' ? ACCEPTED : DECLINED;
  }

  // Fail closed: with no consent manager on the page, SmartCode stays blocked.
  publish(PENDING);

  var cm = w.Osano && w.Osano.cm;
  if (!cm) { return; }

  cm.addEventListener('osano-cm-initialized', function (consent) {
    publish(toState(consent));
  });
  // Fires when preferences are saved, including a later withdrawal of consent.
  // (osano-cm-consent-changed fires on a toggle before save, so it is ignored.)
  cm.addEventListener('osano-cm-consent-saved', function (consent) {
    publish(toState(consent));
  });
})(window);
// HTH Guide Excerpt: end wingify-osano-consent-bridge
