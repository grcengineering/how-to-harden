// HTH Pack Contract: v1
//   control: sift-1.2
//   guide: https://howtoharden.com/guides/sift/#12-keep-page-titles-addresses-and-referrers-clean
//   profile: L1
//   mode: mutating (sends one page view to your Sift account)
//   requires: the loader from control 1.1 on the same page
// =============================================================================
// HTH Sift Control 1.2: Keep Page Titles, Addresses and Referrers Clean
// Profile Level: L1 (Crawl)
// Frameworks: NIST SI-12, PT-2
// _setRedactedQueryParams and _trackPageview (read 2027-01-01):
//   https://developers.sift.com/docs/curl/javascript-api/overview
// Sift documents that redaction keeps the parameter name, drops its value,
// does not touch the #fragment, and must be set before _trackPageview.
// Title, path and fragment have no redaction setting, so this code refuses to
// send the page view at all when any of them is not what you approved.
// =============================================================================

// HTH Guide Excerpt: begin clean-pageview
// Returns the reasons this page must not be reported. Empty means clean.
// Sift's redaction blanks values but keeps query NAMES, so a name that nobody
// approved (such as ?reset-token-abc123) withholds the page view.
// Query names exactly as written in the address, split on '&' and on ';' as some
// servers do. They are not decoded, so ?%71=1 is not taken for an approved "q".
function siftQueryNames(search) {
  return search.replace(/^\?/, '').split(/[&;]/).filter(Boolean).map((pair) => pair.split('=')[0]);
}

// True when an address is http(s) with no login, not even an empty one ("https://@host").
function siftCleanAuthority(address) {
  let url = null;
  try { url = new URL(address); } catch { return false; }
  return (url.protocol === 'https:' || url.protocol === 'http:')
    && !/^[a-z][a-z0-9+.-]*:\/*[^/?#]*@/i.test(address) && !url.username && !url.password;
}

function siftPageProblems(approvedTitle, approvedQueryNames = []) {
  const problems = [];
  if (!approvedTitle || document.title !== approvedTitle) problems.push('title');
  if (window.location.hash) problems.push('fragment');
  // A login in the page address would be sent as the page address.
  if (!siftCleanAuthority(window.location.href)) problems.push('login');
  const allowed = new Set(approvedQueryNames);
  for (const name of siftQueryNames(window.location.search)) {
    if (!allowed.has(name)) { problems.push('query name'); break; }
  }
  // Sift reads the top window's referrer first, so never run inside a frame.
  if (window.top !== window) problems.push('framed');
  if (document.referrer) {
    // "Referrer-Policy: strict-origin" on your site leaves only the origin.
    // An address that cannot be read, or carries a login or fragment, is not clean.
    let from = null;
    try { from = new URL(document.referrer); } catch { from = null; }
    if (!from || !siftCleanAuthority(document.referrer) || from.pathname !== '/' || from.search || from.hash) {
      problems.push('referrer');
    }
  }
  return problems;
}

function sendCleanPageview(approvedTitle, approvedQueryNames = []) {
  const problems = siftPageProblems(approvedTitle, approvedQueryNames);
  if (problems.length) {
    // Report the reason to your own logs, never the value that caused it.
    console.warn('Sift page view withheld:', problems.join(', '));
    return false;
  }
  // Blank every query value on the page. Every name here was approved above.
  const names = [...new Set(siftQueryNames(window.location.search))];
  if (names.length) window._sift.push(['_setRedactedQueryParams', names]);
  window._sift.push(['_trackPageview']);
  return true;
}
// HTH Guide Excerpt: end clean-pageview
