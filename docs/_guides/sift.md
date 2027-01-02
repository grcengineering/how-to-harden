---
layout: guide
title: "Sift Hardening Guide"
vendor: "Sift"
slug: "sift"
tier: "2"
category: "Security"
description: "Fraud-prevention platform hardening for Sift: limiting the web snippet, mobile SDKs and Events API to named data elements, plus console access, API keys, script integrity and deletion of data already sent"
version: "0.2.0"
maturity: ["ai-drafted"]
last_updated: "2027-01-02"
---

## Overview

Sift (Sift Science, Inc.) scores users for fraud. It learns from three streams: a **JavaScript snippet** on your pages, **mobile SDKs** in your apps, and **events your servers send**. The first two collect on their own. Sift's documentation says they record "what pages they are visiting, which devices they are using, how long they spend on each page", and "we automatically collect this data when you add our JavaScript snippet to your website and our Mobile SDKs to your app".

That default is the main risk. A page title, a page address or a phone's location can hold something private, and it leaves without anyone deciding that it should. This guide puts that decision first, then covers the usual account controls.

### Can Sift Collect Only the Fields You Name?

**Not with a Sift setting.** No option that limits collection to a list of fields was found in Sift's documentation, its published web script (version 122) or the source of its iOS, Android and React Native SDKs, all read on 2027-01-01. What Sift does offer removes specific things. The rest has to be enforced on your side, before the data leaves.

| Data | Sent by default | What Sift lets you do | What only you can do |
|------|-----------------|-----------------------|----------------------|
| Page title | Yes, first 100 characters | Nothing | Load Sift only where the title is fixed ([1.1](#11-load-sift-only-on-pages-you-name), [1.2](#12-keep-page-titles-addresses-and-referrers-clean)) |
| Page address and referrer | Yes, first 200 characters each | Blank the values of query parameters you list | Keep paths and fragments clean ([1.2](#12-keep-page-titles-addresses-and-referrers-clean)) |
| Browser and device fingerprint | Yes | Nothing | Filter the request ([1.3](#13-filter-the-web-beacon-to-named-fields)) |
| Phone location | Yes, if the app has the permission | Turn it off | Check every release ([1.4](#14-turn-off-mobile-location-and-name-your-screens)) |
| Screen names in apps | Yes | Set your own name | Use a fixed list ([1.4](#14-turn-off-mobile-location-and-name-your-screens)) |
| Phone model, network addresses and other device details | Yes | Nothing | Relay and filter ([1.5](#15-relay-mobile-data-through-your-own-filter)) |
| Fields your servers send | No, you choose | Nothing rejects a field you did not plan | Allowlist before sending ([1.6](#16-send-only-named-fields-to-the-events-api)) |
| IP address and browser name of the connection | Yes, as with any request | Nothing | A relay hides them on mobile; the web filter does not |

For a true allowlist, use 1.1, 1.2 and 1.3 on the web, 1.4 and 1.5 in apps, and 1.6 on servers, then prove it with 5.1. Controls 1.3 and 1.5 change what Sift receives in a way its documentation does not describe. Agree on them with Sift in writing first, and expect weaker fraud scores, because device data is a large part of what it scores.

### Why This Guide Starts With Data Collection

In its notice [Chat titles and location data erroneously shared with our fraud prevention provider](https://support.claude.com/en/articles/19350237-chat-titles-and-location-data-erroneously-shared-with-our-fraud-prevention-provider), Anthropic says it "unintentionally sent chat, project, and artifact titles to Sift", that page addresses could include the text of a pre-filled prompt, and that in some limited cases mobile location was shared. It adds that "Sift doesn't need all this data, and we shouldn't have sent it."

The notice does not say what caused it. **This guide's own reading**, not a statement by Anthropic or Sift, is that those data types match what Sift's web script and mobile SDKs collect by default.

### Intended Audience
- Web and mobile engineers who install or maintain the Sift snippet and SDKs
- Security and GRC teams reviewing a fraud-prevention vendor
- Privacy teams deciding which data elements Sift may receive
- Fraud and trust-and-safety teams who own the Sift Console

### How to Use This Guide
- **L1 (Crawl):** Essential controls for all organizations
- **L2 (Walk):** Enhanced controls for security-sensitive environments
- **L3 (Run):** Strictest controls, for products that handle private content

### Scope
This guide covers the JavaScript snippet, the iOS, Android and React Native SDKs, the Events API, the Privacy Rights API, Sift MCP, API and webhook keys, and console access. It does not cover score thresholds, workflow design, chargeback handling or Sift's own infrastructure.

**What was tested.** The web, server and API code in this guide ran against local stand-ins on 2027-01-01, and the web filter also ran in Chromium 158 with a stand-in for Sift's script. After a line-by-line review of the code, the corrected code and its tests ran again against local stand-ins on 2027-01-02, in Node.js rather than a browser. Nothing has run against a live Sift account or Sift's real script. Sift's help articles on [single sign-on](https://siftscience.zendesk.com/hc/en-us/articles/360024204413-Configuring-Single-Sign-On), [roles](https://siftscience.zendesk.com/hc/en-us/articles/360019939274-Setting-User-Roles-Permissions) and [two-factor authentication](https://siftscience.zendesk.com/hc/en-us/articles/205387088-How-do-I-enable-two-factor-authentication) can be read without signing in, and the console steps in section 2 follow them as read on 2027-01-02. The help center records them as last updated on 2020-11-10 (single sign-on), 2023-08-23 (roles) and 2024-04-02 (two-factor authentication), so the console may have changed since. None of those steps has been checked in a live console.

Still untested, because each needs a live Sift account or Sift's agreement:

- Every console path and button named in section 2, including **Developer** → **API Keys**, **Account Settings** → **Team** → **Security** and the **MCP Keys** section
- Single sign-on, roles and two-factor authentication as a live console applies them
- Privacy Rights API calls (2.3, 4.1, 4.2), which Sift offers only to a limited list of customers
- Decision webhook signatures (3.2) as Sift really sends them
- The Events API wrapper (1.6) with a sandbox key
- The web filter (1.3) and service worker with Sift's real `s-122.js`, and the mobile relay (1.5) with real SDK uploads
- SDK location settings, `setScreenTitle` and `setPageName` (1.4) on real devices
- All twelve monitoring checks on real traffic and real copies of user data
- Sift MCP sign-in through OAuth and MCP keys (2.4)

---

## Table of Contents

1. [Limit What Sift Collects](#1-limit-what-sift-collects)
2. [Console and API Access](#2-console-and-api-access)
3. [Script and Webhook Integrity](#3-script-and-webhook-integrity)
4. [Data Already Sent](#4-data-already-sent)
5. [Release Assurance](#5-release-assurance)
6. [Compliance Quick Reference](#6-compliance-quick-reference)

---

## 1. Limit What Sift Collects

### 1.1 Load Sift Only on Pages You Name

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 2.7, 3.1 |
| NIST 800-53 | CM-7, PT-2, SI-12(1) |

#### Description
Load the Sift script only on a short list of exact paths, such as sign-up, login and checkout. Use a per-page Content Security Policy so that the script cannot run anywhere else.

#### Rationale
**Why This Matters:**
- Sift's sample snippet sits just after the opening body tag and records a page view as soon as it loads, so adding it to a shared layout reports every page
- Each page view carries the page title, the address and the referrer, so pages that show private content should never load the script at all
- A code review catches today's template; a policy header also stops a tag manager or a later template from adding it back
- Sift itself says not to put the snippet on internal tools that act as a user

**Attack Prevented:** Silent over-collection of private page content by a third-party script

**Real-World Incidents:**
- Anthropic's notice (the page gives no publication date): titles of chats, projects and artifacts were sent to Sift by mistake (see the overview). Keeping the script off content pages would keep those titles from being read

#### Prerequisites
- A written list of the pages where a fraud signal is needed, agreed with the fraud and privacy teams
- Control of the response headers on your site

#### ClickOps Implementation

**Step 1: Find where Sift loads today**
1. Search your code, templates and tag managers for `cdn.sift.com`, `s.js`, `_sift` and `siftscience.com`
2. Write down every page that loads it and why

**Step 2: Cut the list**
1. Keep only the pages where a fraud decision is made
2. Remove the snippet from shared layouts and tag managers, and add the loader below to the named pages
3. Never load it on internal tools, admin pages or support consoles where staff act as a user or view a user's account. Sift's JavaScript documentation says not to, because staff activity would be recorded as that user's. List those paths among the pages that must not load Sift, in the audit below and in the monitoring check, so a later change is caught

**Step 3: Send opaque user IDs**
1. Pass `_setUserId` (and `$user_id` in 1.6) a random internal ID that means nothing outside your systems
2. Never use an email address, a username or a phone number. Sift's own examples suggest usernames or email addresses, and the ID goes with every page view and event, so a readable ID makes every other field personal too

**Step 4: Enforce it with headers**
1. On named pages, allow `https://cdn.sift.com` in `script-src` and `https://hexagon-analytics.com` in `img-src`
2. On every other page, leave both out and avoid broad sources such as `https:`, `*` and `'strict-dynamic'`, which lets any trusted script add Sift's script
3. The audit below reads every policy header a page sends, and treats a redirect as unknown, so run it on the final address of each page
4. Sift publishes no Content Security Policy list. These hosts come from its snippet and from script version 122, so check them again when you change versions

**Step 5: Mind single-page apps**
1. Once loaded, the script stays in memory until a full page load, so leave a named page with a normal navigation
2. Send a page view only from the code in 1.2, never from a generic route-change hook

**Time to Complete:** ~2 hours, plus the page review

#### Code Implementation

{% include pack-code.html vendor="sift" section="1.1" %}

---

### 1.2 Keep Page Titles, Addresses and Referrers Clean

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.1, 16.1 |
| NIST 800-53 | SI-12(1), PT-2 |

#### Description
Give every page that loads Sift a fixed title, keep user text out of its address, send only the site origin as the referrer, allow only query parameter names you approved, and blank all query values with `_setRedactedQueryParams`. Withhold the page view when any of these is not as expected.

#### Rationale
**Why This Matters:**
- Script version 122 always sends the title, the address and the referrer, and offers no switch for the title
- `_setRedactedQueryParams` keeps the parameter name and drops its value. It works on a list you maintain, it is case-sensitive, and it leaves paths and anything after `#` untouched. A name can hold private text too, as in `?reset-token-abc123`, so the code withholds the page view when a name is not on your list
- The referrer matters as much as the page: a person who moves from a private page to checkout brings that page's address along
- Search text, prompts, invite codes and reset tokens often travel in addresses

**Attack Prevented:** Leakage of private text through page titles, query strings, fragments and referrers

**Real-World Incidents:**
- Anthropic's notice (undated page): page addresses "may have included that prompt" when someone opened a link with a pre-filled prompt. Blanking query values, or refusing to report such a page, would remove it

#### Prerequisites
- Control 1.1 in place, so that the list of pages is short

#### ClickOps Implementation

**Step 1: Fix the titles**
1. On each named page, use one constant title that contains no name, search text or record title

**Step 2: Move user text out of addresses**
1. Send search text and pre-filled content in a request body, not in the address
2. If a link must carry it, read it, then remove it with `history.replaceState` before Sift loads
3. List the query parameter names each named page may have, and pass that list to the function below. Any other name withholds the page view

**Step 3: Shorten the referrer**
1. Send the header `Referrer-Policy: strict-origin` on every page of the site, not only the named ones, because the page being left sets the referrer
2. Avoid `strict-origin-when-cross-origin` here. It still gives the full address to your own next page, which is what Sift reads

**Step 4: Send the page view through the check**
1. Replace every direct `_trackPageview` call with the function below

**Time to Complete:** ~2 hours

#### Code Implementation

{% include pack-code.html vendor="sift" section="1.2" %}

---

### 1.3 Filter the Web Beacon to Named Fields

**Profile Level:** L3 (Run)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.1 |
| NIST 800-53 | SC-7, AC-4, SI-12(1) |

#### Description
Run a service worker on your site that sees every request to a Sift host before it leaves the browser. It lets the pinned script load unchanged, rewrites the page-view beacon to keep only the fields you named, and blocks every other Sift request. Load Sift only once that worker controls the page.

#### Rationale
**Why This Matters:**
- This is the only control here that turns Sift's web collection from "everything except" into "only these"
- Version 122 sends dozens of fields in the address of an image request. Besides the title, address and referrer they include the user agent, language, time zone, screen size, a canvas fingerprint, and signs of private browsing, ad blocking and automation
- A new script version can add fields. An allowlist drops them by default, where a blocklist would let them through
- The worker refuses any Sift request that is not the pinned script or the known beacon, on any Sift host, so a change in Sift's format stops data instead of leaking it

**Attack Prevented:** Collection of unnamed data elements, including fields added by a later script version

#### Prerequisites
- **Sift's written agreement.** Its [terms](https://sift.com/legal-and-compliance/tos/) require customers to implement the software as documented (section 2.2) and not to modify the service (section 5.4(d)). Whether a filter on your own site counts is a question for Sift and your counsel, and this guide takes no position
- HTTPS, and a service-worker scope that covers the named pages
- Agreement with the fraud team on which fields stay, since removing device fields weakens scoring

#### ClickOps Implementation

**Step 1: Choose the fields**
1. Start from the eight in the code: beacon key, time, random number, version, end marker, session ID, user ID and visitor ID
2. Ask Sift which of them it needs to accept a page view. Its documentation does not name or describe these fields

**Step 2: Deploy the worker**
1. Serve the file from your site root as `/sift-filter.js`, without a long cache time
2. Give that file its own header, `Content-Security-Policy: default-src 'none'; connect-src https://hexagon-analytics.com`, so the worker can reach only Sift's beacon host
3. If you already run a service worker, merge the code into it, since one scope has only one worker. Give the merged file a new name and pass that address to `siftFilterReady`, so an older copy of your worker without the filter is never taken for it

**Step 3: Gate the loader**
1. Call `siftFilterReady()` first and load Sift only when it answers true. It answers true only when the worker in control is the filter itself, not another service worker
2. Expect no Sift signal on hard reloads and in browsers without service workers. That is the intended failure

**Step 4: Know the limits**
1. The connection still shows Sift the visitor's IP address and browser name
2. The filter controls names, not values, so a user ID that is an email address still goes through
3. The worker passes a beacon only at `hexagon-analytics.com/images/` with a file name of letters and digits. That form comes from the script read on 2027-01-01 and was not checked against live traffic. If Sift uses other characters, the worker blocks the beacon rather than pass it

**Time to Complete:** ~1 day with testing

#### Code Implementation

{% include pack-code.html vendor="sift" section="1.3" %}

---

### 1.4 Turn Off Mobile Location and Name Your Screens

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.1, 4.1 |
| NIST 800-53 | CM-6, PT-2, SI-12(1) |

#### Description
Set the SDK option that disallows location in every app and on every launch, and give each screen a fixed name of your choosing.

#### Rationale
**Why This Matters:**
- All three SDKs collect location by default once your app has the permission, even if it was granted for an unrelated feature. Sift says its SDK does not ask for the permission itself
- On iOS the setting is not saved between launches, so it has to run each time the app starts
- The example in the React Native README passes `false` for this option, which allows location. Copying it turns location on
- Without your own screen names, iOS sends the class name of the view controller, Android sends the activity's class name, React Native on iOS sends none, and React Native on Android sends the class name of the React context. A class name can still say what a screen is for
- There is no switch for the remaining device data: model, carrier, system version, device name on iOS, device IDs, network addresses and signs of a jailbroken or rooted phone

**Attack Prevented:** Unintended collection of precise location and private screen titles

**Real-World Incidents:**
- Anthropic's notice (undated page): "If a user had given the Claude mobile app location access, Sift may have collected your device's location on apps released between September 2025 and July 2026"

#### Prerequisites
- SDK versions that support manual screen names: iOS 2.2.7, Android 1.4.0 or React Native 2.0.0, or later

#### ClickOps Implementation

**Step 1: Turn location off**
1. iOS: set `disallowCollectingLocationData` to YES on the shared Sift object right after you first get it, before setting the account
2. Android: add `.withDisallowLocationCollection(true)` to the `Sift.Config.Builder`
3. React Native: pass `true` as the third argument of `setSiftConfig`

**Step 2: Name the screens**
1. Call `setScreenTitle` on iOS or Android, or `setPageName` in React Native, with a value from a fixed list
2. Never pass a route, a document title or a contact name

**Step 3: Remove permissions you do not need**
1. If no feature of yours uses location, drop the permission. That stops collection whatever the SDK setting says

**Step 4: Check old versions**
1. People keep old builds for months, so note the first fixed version and consider requiring an update

**Time to Complete:** ~1 hour per app, plus a release

#### Code Implementation

{% include pack-code.html vendor="sift" section="1.4" %}

---

### 1.5 Relay Mobile Data Through Your Own Filter

**Profile Level:** L3 (Run)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.1 |
| NIST 800-53 | SC-7, AC-4, SI-12(1) |

#### Description
Point the SDK's `serverUrlFormat` at a small service of your own that removes every field you did not name, then forwards the rest to Sift.

#### Rationale
**Why This Matters:**
- The SDKs have one privacy switch, location. Everything else can be limited only after the SDK has collected it
- A relay works for app versions already released, as long as they point at it, so a mistake can be fixed without waiting for app-store updates
- Sift receives the relay's IP address instead of the phone's

**Attack Prevented:** Collection of unnamed device and network data from mobile apps

#### Prerequisites
- **Sift's written agreement**, for the same reasons as 1.3. The SDKs expose `serverUrlFormat` and mention it for a test server, not for a filter
- A service with TLS, monitoring and capacity for your app's traffic

#### ClickOps Implementation

**Step 1: Run the relay**
1. Deploy the service below behind your TLS front end, with your account ID set. It refuses to start with an upstream address that is not HTTPS, because the SDK's key travels with each upload
2. Keep request bodies out of its logs

**Step 2: Point the apps at it**
1. Set `serverUrlFormat` to your relay's address, with the placeholder `%@` on iOS and `%s` on Android
2. Keep control 1.4 in place as well, so that location never leaves the phone

**Step 3: Agree on the fields**
1. Start from the list in the code and add a field only with a written reason
2. Ask the fraud team to compare scores before and after in the sandbox

**Time to Complete:** ~2 days with testing

#### Code Implementation

{% include pack-code.html vendor="sift" section="1.5" %}

---

### 1.6 Send Only Named Fields to the Events API

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.1, 16.1 |
| NIST 800-53 | SI-12(1), AC-4, PT-2 |

#### Description
Put one function between your servers and Sift's Events API. It holds the approved fields for each event, removes everything else and refuses events nobody approved.

#### Rationale
**Why This Matters:**
- The Events API accepts Sift's reserved fields and any custom field you add, and no setting that rejects unplanned fields was found in its documentation
- Passing a whole user or order object is the easy way to write the integration, and it starts sending each new column the day someone adds it
- Sift's terms (sections 1 and 5.4) bar sending sensitive personal information such as full card numbers, government IDs, passwords and health data, so an accidental field can also breach the contract
- Reserved fields include names, addresses, phone numbers and message content. A field being documented does not mean that you need to send it

**Attack Prevented:** Accidental disclosure of personal or regulated data through server-side events

#### Prerequisites
- A list of events and fields with a reason for each, approved by the privacy team

#### ClickOps Implementation

**Step 1: Write the list**
1. For each event, start from the fields Sift marks as required and add only those the fraud team can explain
2. Use an opaque user ID. Sift's examples allow a username or an email address, which makes every other field personal

**Step 2: Close other paths**
1. Search for direct calls to `api.sift.com` and to Sift's client library, and move them to the wrapper
2. Fail the build when new code calls the library directly

**Step 3: Try it in the sandbox**
1. Use a sandbox key first, and compare the received events in the console with your list
2. Sift's console shows what it received: **Developer** → **Integration Health** lists recent events and their contents, and each user's **Activity** section shows what was recorded for that user. Check both against your list after each change. This comes from a Sift help article last updated on 2019-01-29 and was not checked in a live console

**Time to Complete:** ~1 day

#### Code Implementation

{% include pack-code.html vendor="sift" section="1.6" %}

---

## 2. Console and API Access

No IP allowlisting for the Sift Console or API was found in Sift's public documentation or help center (2027-01-02), so none of the controls below limits where a login or key can be used from.

### 2.1 Enforce SAML Single Sign-On

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 6.3, 6.7 |
| NIST 800-53 | IA-2, IA-2(1), AC-2 |

#### Description
Sign in to the Sift Console through your identity provider, with phishing-resistant multi-factor authentication enforced there. Keep password exceptions to a minimum, and remove leavers on Sift's **Team** page as well as in the identity provider.

#### Rationale
**Why This Matters:**
- The console shows each user's activity, devices, orders and linked accounts, so one login opens a detailed record of your customers
- Sift's two-factor authentication "only applies to password based logins". For people who sign in through single sign-on, multi-factor authentication has to be set in the identity provider
- Single sign-on does not end access on its own. Sift does not provision or deprovision users automatically, and "users remain logged into the Sift Console for 1 week, so removing them from your IDP does not immediately block their access". Only removing the person on the **Team** page does that
- Password login can stay open after single sign-on is on, through **SSO exceptions** for guests, contractors and administrators, so each exception is a password account to protect

**Attack Prevented:** Account takeover through stolen or reused passwords, access by former staff

#### Prerequisites
- A SAML 2.0 identity provider. Sift publishes setup articles for Okta, OneLogin, Google and Auth0
- An administrator role in the Sift Console, which is needed to turn single sign-on on
- Sift's help article [Configuring Single Sign-On](https://siftscience.zendesk.com/hc/en-us/articles/360024204413-Configuring-Single-Sign-On), readable without a customer login (read 2027-01-02; last updated 2020-11-10, so the console may have changed). The steps below follow it and have not been checked in a live console

#### ClickOps Implementation

**Step 1: Connect the identity provider**
1. Create the Sift application in the identity provider, following Sift's article for your provider, and assign only the people who need it
2. Require phishing-resistant multi-factor authentication for that application
3. In the Sift Console, open **Account Settings** → **Team** → **Security**
4. Enter the SAML endpoint URL, the Issuer URL and the certificate from the identity provider
5. Click **Test Integration**. Sift's article says that if this fails, you have to go back to the settings page yourself

**Step 2: Set the options and roll out**
1. Set the default role for new single sign-on users to the narrowest role in 2.2. Anyone assigned the application in the identity provider gets this role on first login, even if nobody invited them
2. Sift's article says single sign-on cannot be tested in sandbox mode. Turn it on for one user first, then for the rest
3. Click **Save**. Sift says people already signed in are logged out within one hour and must sign in again through single sign-on

**Step 3: Keep exceptions few**
1. Under **SSO exceptions**, allow password login only for guests or contractors with no identity provider account, and for at most two administrators who need access during an identity provider outage
2. Each exception signs in with a password. Have each of those people turn on two-factor authentication under **Account** → **Your Profile** → **Set up two-factor authentication**, as described in Sift's [help article](https://siftscience.zendesk.com/hc/en-us/articles/205387088-How-do-I-enable-two-factor-authentication), and store emergency credentials in a vault
3. Sift's two-factor authentication uses a code-generating app, such as Google Authenticator or Duo Mobile. Phishing can defeat those codes, which is another reason to keep exceptions few

**Step 4: Offboard in both places**
1. When someone leaves, remove them in the identity provider and also on the Sift **Team** page, because removal in the identity provider leaves their console session open for up to a week

**Time to Complete:** ~1 hour

**Automation:** ClickOps only. No public Sift API for sign-on settings was found in the [developer documentation](https://developers.sift.com/docs) (2027-01-02).

---

### 2.2 Assign Least-Privilege Console Roles

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 5.4, 6.8 |
| NIST 800-53 | AC-2, AC-6 |

#### Description
Give each console user the narrowest default or custom role that fits the job, and review the list every quarter.

#### Rationale
**Why This Matters:**
- Sift's [roles article](https://siftscience.zendesk.com/hc/en-us/articles/360019939274-Setting-User-Roles-Permissions) (read 2027-01-02) describes eight default roles and custom roles with control over individual features, managed under **Account Settings** → **Team**, so nobody needs an administrator role to review cases
- Few people need the developer pages that hold API keys, the webhook signature key and MCP keys. In a custom role this is the **Manage API Keys** feature
- No customer-visible audit log or export was found in Sift's public documentation (2027-01-02). Sift's [Trust and Safety Security](https://sift.com/legal-and-compliance/trust-and-safety-security/) page says that its own "security events and audit logs are forwarded to a central Security Information and Event Management (SIEM) solution", which is Sift's internal monitoring, not a log you can read. That makes preventing misuse more important, because noticing it later is harder

**Attack Prevented:** Insider misuse, and wider damage from one compromised account

#### ClickOps Implementation

**Step 1: Sort people by task**
1. Case reviewers: view and decide on cases, nothing more, such as Sift's **Agent** or **Analyst** default role
2. Fraud managers: workflows and decisions. Sift's **Manager** role adds users, so prefer a custom role without **Manage Team Members** where that is not needed
3. Integration engineers: developer pages, in the sandbox first. Sift says its **Developer** role cannot view customer data or apply decisions in production
4. Administrators: two named people

**Step 2: Review**
1. Each quarter, in **Account Settings** → **Team**, compare the user list with your identity provider and remove anyone who has left or changed jobs
2. Ask Sift which admin and data-access logs it keeps and how to request them, and record the answer

**Time to Complete:** ~1 hour, then quarterly

**Automation:** ClickOps only. No public Sift API for console users or roles was found in the [developer documentation](https://developers.sift.com/docs) (2027-01-02).

---

### 2.3 Scope API Keys and Separate Sandbox

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.3, 6.8 |
| NIST 800-53 | AC-6, IA-5 |

#### Description
Use a restricted key for each side job, keep sandbox and production keys apart, and give the Privacy Rights permission to one job only.

#### Rationale
**Why This Matters:**
- Sift keys can be limited to any of twelve documented areas (table below), so a leaked reporting key does not have to expose users
- Sift says restricted keys are for applications that need partial access and "should not be used for the standard Sift integration", so the main integration key stays broad and needs the strongest protection
- A key with the Privacy Rights permission can request a copy of a user's data, or its deletion
- The beacon key in web pages and apps is public by design. Treat the API key as the secret

**Attack Prevented:** Bulk reading or deletion of user records with a leaked key

#### ClickOps Implementation

**Step 1: List the keys**
1. In the Sift Console, open **Developer** → **API Keys** and switch between production and sandbox
2. Give each key one owner and one purpose, and revoke any key that has neither

**Step 2: Split the duties**
1. Create a restricted key for each side application, such as chargeback tools or reporting, with only the scopes its job needs
2. Grant **Privacy Rights API** only to the job that handles privacy requests, and disable that key between runs if they are rare

Sift's [authentication page](https://developers.sift.com/docs/curl/apis-overview/authentication) lists twelve scopes for a restricted key (read 2027-01-02). The jobs below are this guide's suggestions, not Sift's.

| Scope | Typical job | Sensitivity |
|-------|-------------|-------------|
| Events API | A service that sends events but is not the main integration | Medium: it can send data about any user |
| Scores (Score and Rescore) | A service that reads risk scores | Medium |
| Feedback (Labels and Decisions) | A case tool that applies labels or decisions | Medium: it can block or clear users |
| Device Fingerprinting | A tool that looks up device data | Medium |
| Verifications API | A service that runs Sift's verification product. The page read names this scope but does not describe it | Medium |
| Webhooks API | A support tool or data warehouse that works with Sift's webhooks | Medium |
| Retrieve Orders | Chargeback tools | Medium |
| Console widget API | An internal tool that uses Sift's console widget. The page read names this scope but does not describe it | Medium |
| **Merchant Management API** | Only the job that manages a payment provider's merchant records in Sift | **High**: it can create and change the merchant records your fraud team relies on |
| **Privacy Rights API** | Only the job that handles privacy requests | **High**: it can copy or delete whole users |
| Workflow List API | A tool that maintains workflow lists | Medium |
| Global Profile API | A tool that reads a user's identity statistics across the Sift network | **High**: Sift says it returns identity links, transaction history, chargebacks and decisions from across its network, including other Sift customers |

Give each of the three high-sensitivity scopes its own key, with one owner and a run schedule. The sensitivity ratings are this guide's own.

**Step 3: Store and rotate**
1. Keep keys in a secrets manager, never in front-end code or a mobile app
2. Rotate after staff changes. The console lets you edit, disable and revoke keys

**Time to Complete:** ~1 hour

**Automation:** Keys are managed in the console only. No key-management API was found in the [developer documentation](https://developers.sift.com/docs) (2027-01-02). The script below tests one documented permission from outside.

#### Code Implementation

{% include pack-code.html vendor="sift" section="2.3" %}

---

### 2.4 Restrict Sift MCP Access

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 6.8, 3.3 |
| NIST 800-53 | AC-6, AC-3, IA-5 |

#### Description
Leave Sift's MCP server unused until someone needs it. Then connect AI assistants with a personal sign-in instead of a shared key, and keep them away from untrusted text in the same session.

#### Rationale
**Why This Matters:**
- Sift's MCP server at `https://mcp.sift.com/mcp` lets an AI assistant search users, read a user's attributes, scores and decisions, and run totals across users
- Sift describes the server as letting an agent "read your Sift data". Its seven documented tools are lookups and searches, and Sift's page does not say whether any tool can change data. The records they return still enter the assistant's context and can leave through any other tool it has
- Names, messages and other text in those records come from your users, and some of them are fraudsters. An assistant can mistake that text for an instruction
- An MCP key works for anyone who holds it. Sift says to "treat a key like a password", and also supports OAuth with a console account, which ties access to one person

**Attack Prevented:** Bulk extraction of user records through an AI assistant, prompt injection carried in user-supplied text

#### ClickOps Implementation

**Step 1: See what exists**
1. In the Sift Console, open **Developer** → **API Keys** and find the **MCP Keys** section
2. Delete or disable any key without a named owner. Production and sandbox have separate keys

**Step 2: Prefer a personal sign-in**
1. Connect assistants through OAuth with a console account whose role is as narrow as in 2.2
2. If a key is unavoidable, create one per use with **New MCP Key** and store it in a secrets manager

**Step 3: Limit the assistant**
1. Require a person to confirm each Sift tool call
2. Do not combine Sift with tools that can send mail, post messages or fetch arbitrary addresses in the same session
3. Start with sandbox data

**Time to Complete:** ~30 minutes

**Automation:** ClickOps only. MCP keys are created, disabled and deleted in the console, per the Sift MCP section of the [developer documentation](https://developers.sift.com/docs) (2027-01-02).

---

## 3. Script and Webhook Integrity

### 3.1 Pin the Sift Script Version

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 2.7, 16.11 |
| NIST 800-53 | SI-7, SR-3, SC-18 |

#### Description
Load a numbered version of Sift's script with its published integrity hash, instead of the `s.js` address whose content can change at any time.

#### Rationale
**Why This Matters:**
- The sample snippet loads `https://cdn.sift.com/s.js`. Whatever that address serves runs with full access to your sign-up and checkout pages
- With subresource integrity the browser refuses the script if a single byte differs
- A fixed version also fixes the set of fields collected, so a privacy review stays true until you choose to move
- Sift supports each version only for a limited time, so pinning needs an owner and a calendar entry

**Attack Prevented:** Supply-chain compromise of a third-party script, unannounced changes in data collection

#### ClickOps Implementation

**Step 1: Take the version and hash from Sift**
1. In the [developer documentation](https://developers.sift.com/docs), open **JavaScript Snippet** → **SRI Integration**
2. Copy the script address and hash together. On 2027-01-02 the newest listed version was still 122

**Step 2: Put them in the loader**
1. Update `SIFT_SCRIPT` in the loader from 1.1 and keep `crossOrigin` set to `anonymous`

**Step 3: Review before each move**
1. Run control 5.1 with the new version in staging and compare its field names with your list
2. If a pinned version is withdrawn, the script fails to load and Sift gets no browser signal. Make sure that your fraud rules tolerate this

**Time to Complete:** ~30 minutes, then at each version change

#### Code Implementation

{% include pack-code.html vendor="sift" section="3.1" %}

---

### 3.2 Verify Decision Webhook Signatures

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 16.1 |
| NIST 800-53 | SI-10, IA-9, SC-8 |

#### Description
Create a SHA-256 webhook signature key and refuse every Sift webhook whose signature does not match the exact body received.

#### Rationale
**Why This Matters:**
- Decision webhooks tell your systems to block or clear an account or an order. Anyone who finds the address could send one
- Sift signs each delivery in the `X-Sift-Science-Signature` header and recommends SHA-256 over SHA-1
- There is one active key per account, created in production and also used for the sandbox, so a leak in a test system exposes production
- Sift ended IP allowlisting for webhooks on 2020-09-01 because its sending addresses change, per its help article "Should I whitelist any of Sift's IP addresses?" (last updated 2023-05-17). The signature is the only check on the sender
- The documented signature covers the body only, with no time stamp or delivery ID, so a captured genuine delivery can be sent again and still verify

**Attack Prevented:** Forged decisions that clear a fraudster or lock out a real customer

#### ClickOps Implementation

**Step 1: Create the key**
1. In the Sift Console, open **Developer** → **API Keys** in production mode
2. Create the webhook signature key and choose SHA-256
3. Store it in a secrets manager

**Step 2: Check it in your receiver**
1. Serve the receiver over HTTPS only, and do not rely on an IP allowlist for Sift's addresses
2. Compute the signature over the raw bytes, before parsing the JSON. Sift's own Python sample signs `json.dumps(request.json)`, which re-serializes the body and can differ from what was sent, so do not copy that line
3. Compare in constant time and answer 401 when it fails
4. Treat a delivery as a hint, not an order: look up the decision through the API before an action you cannot undo, and make the handler safe to run twice, because a replayed delivery still verifies

**Step 3: Plan the change of key**
1. Only one key is active at a time, so changing it briefly breaks verification. Rehearse the switch in a quiet hour

**Time to Complete:** ~1 hour

#### Code Implementation

{% include pack-code.html vendor="sift" section="3.2" %}

---

## 4. Data Already Sent

### 4.1 Delete User Data Already Sent

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.5 |
| NIST 800-53 | SI-12(3), SI-18(4) |

#### Description
Stop the unwanted collection, then ask Sift to delete what it holds, through the Privacy Rights API or through Sift support.

#### Rationale
**Why This Matters:**
- Fixing the snippet or the app does nothing about records Sift already has
- Sift added this API in December 2026. It covers a whole user. No way to delete one field, such as page titles, was found, so a narrow clean-up has to be agreed with Sift directly
- The API "is available to a limited list of customers", and Sift's team reviews each request. It can be rejected, for example when Sift links the user to fraud
- Sift's [Service Privacy Notice](https://sift.com/legal-and-compliance/service-privacy-notice/) sets no fixed retention period, says that some data may be kept after a deletion request, and says that customer data trains models shared across its network
- Deleting a user also removes the history that Sift scores them on

**Attack Prevented:** Continued exposure of data that should never have been sent

#### Prerequisites
- The collection fixed first. Otherwise the data comes back
- Access to the Privacy Rights API from Sift, and a key with that permission (see 2.3)
- Legal review. Notice duties, legal holds and fraud cases can all change what you may delete

#### ClickOps Implementation

**Step 1: Define what was sent**
1. Write down which fields, from which pages or app versions, between which dates
2. List the affected users by the same user ID that you send to Sift

**Step 2: Ask Sift for the narrow fix first**
1. Through your account contact or support, ask whether Sift can remove only the affected fields and dates, and whether the data was used in shared models
2. Get the answer and the completion date in writing

**Step 3: Delete whole users where that is right**
1. Run the script below. It previews by default
2. Follow the status of each request. `ACCEPT` means "approved to move forward", and the documentation describes no later status
3. Sift's documented limits for this API, which the script follows: request type `FORGET`, at most 100 users per call (more returns 400), and 5 requests per second and 50 per 15 minutes per key for creating requests and reading their status (downloads: 10 per second, 100 per 15 minutes). Over the limit Sift answers 429, and without the permission 403
4. End users can also ask Sift directly through its [data request form](https://sift.com/data-request/). Sift's Service Privacy Notice says such U.S. state requests should go "to the businesses or controllers" that use Sift, which means you

**Time to Complete:** Hours to prepare. Sift's processing time is not documented

#### Code Implementation

{% include pack-code.html vendor="sift" section="4.1" %}

---

### 4.2 Check What Sift Holds About a Test User

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.2, 15.5 |
| NIST 800-53 | CA-7, SI-12 |

#### Description
Plant unique text in a test account's pages, ask Sift for a copy of that user's data, and search the copy for the planted text.

#### Rationale
**Why This Matters:**
- Every other check in this guide looks at your side. This one looks at what arrived
- It tests the whole chain, including a path nobody remembered
- Running it before and after a fix shows whether the fix worked

**Attack Prevented:** Unnoticed collection that your own tests miss

#### Prerequisites
- Access to the Privacy Rights API, as in 4.1
- A test user with no real person's data

#### ClickOps Implementation

**Step 1: Plant the text**
1. As the test user, create content whose title is a unique string, such as `hth-title-7f3a`
2. Put different unique strings in a search, a pre-filled link and a profile field, then visit every page that loads Sift

**Step 2: Ask for the copy**
1. Send an access request for the test user with the script below
2. Download the ZIP once it is ready. Store it as personal data, and delete it after the check

**Step 3: Search it**
1. Run the monitoring check. A hit means that Sift received that text
2. A clean result covers only what Sift chose to return. Sift documents the copy as "a ZIP file containing the user's data in JSON format", but not which fields it holds

**Time to Complete:** ~1 hour of work, plus Sift's review time

#### Code Implementation

{% include pack-code.html vendor="sift" section="4.2" %}

---

## 5. Release Assurance

### 5.1 Test Every Release With Planted Text

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 16.12, 13.6 |
| NIST 800-53 | CA-7, SA-11, SI-4 |

#### Description
Before each release, and after each new Sift script or SDK version, record the traffic of a test account whose pages contain planted text. Fail the release if any of that text goes to Sift.

#### Rationale
**Why This Matters:**
- Collection can change without a change in your Sift code: a new page title, a new route, a new SDK version
- A check on field names misses private text inside an approved field, and this one does not
- The test costs minutes, where a leak found a year later means notices to users

**Attack Prevented:** Slow, unnoticed growth of what is shared with a vendor

**Real-World Incidents:**
- Anthropic's notice (undated page): titles of chats on the web and desktop apps were sent from June 2024 to December 2026

#### Prerequisites
- A staging site or a test account, and a proxy that saves traffic as a HAR file. mitmproxy does this with its `hardump` option

#### ClickOps Implementation

**Step 1: Record at a proxy**
1. Send a test browser or phone through the proxy and visit every page type, not only the ones that should load Sift
2. Do not use the browser's own developer tools for this. They also list the request that the filter in 1.3 stopped

**Step 2: Check the recording**
1. Run the planted-text check below
2. Run the checks from 1.2 and 1.3 on the same recording

**Step 3: Make it a gate**
1. Run it in your release pipeline. Treat FAIL and UNKNOWN alike: neither shows that the release is clean

**Step 4: Follow the vendor**
1. Read Sift's documentation changelog and the SDK release notes each month for new fields

**Time to Complete:** ~1 day to automate, then minutes per release

#### Code Implementation

{% include pack-code.html vendor="sift" section="5.1" %}

---

## 6. Compliance Quick Reference

### SOC 2 Trust Services Criteria Mapping

| Control ID | Sift Control | Guide Section |
|-----------|--------------|---------------|
| CC6.1 | Single sign-on and scoped keys | [2.1](#21-enforce-saml-single-sign-on), [2.3](#23-scope-api-keys-and-separate-sandbox) |
| CC6.3 | Least-privilege roles | [2.2](#22-assign-least-privilege-console-roles) |
| CC6.7 | Limits on data sent to a vendor | [1.1](#11-load-sift-only-on-pages-you-name) to [1.6](#16-send-only-named-fields-to-the-events-api) |
| CC8.1 | Change management: release test with planted text | [5.1](#51-test-every-release-with-planted-text) |
| CC9.2 | Vendor risk: checking what the vendor holds | [4.2](#42-check-what-sift-holds-about-a-test-user) |
| P3.1 | Collection limited to what is needed | [1.1](#11-load-sift-only-on-pages-you-name), [1.4](#14-turn-off-mobile-location-and-name-your-screens) |
| P4.3 | Disposal of personal information | [4.1](#41-delete-user-data-already-sent) |

### NIST 800-53 Rev 5 Mapping

| Control | Sift Control | Guide Section |
|---------|--------------|---------------|
| SI-12(1) | Limit personal data elements | [1.1](#11-load-sift-only-on-pages-you-name) to [1.6](#16-send-only-named-fields-to-the-events-api) |
| AC-4 | Filter outbound data | [1.3](#13-filter-the-web-beacon-to-named-fields), [1.5](#15-relay-mobile-data-through-your-own-filter) |
| AC-6 | Least privilege | [2.2](#22-assign-least-privilege-console-roles), [2.3](#23-scope-api-keys-and-separate-sandbox) |
| SI-7 | Script integrity | [3.1](#31-pin-the-sift-script-version) |
| SI-12(3) | Disposal | [4.1](#41-delete-user-data-already-sent) |
| CA-7 | Continuous check of outbound data | [5.1](#51-test-every-release-with-planted-text) |

### PCI DSS 4.0.1 Mapping

These apply when Sift loads on a payment page that your organization must protect under PCI DSS.

| Requirement | Sift Control | Guide Section |
|-------------|--------------|---------------|
| 6.4.3 | Payment-page scripts are authorized, checked for integrity and inventoried | [1.1](#11-load-sift-only-on-pages-you-name), [3.1](#31-pin-the-sift-script-version) |
| 11.6.1 | Changes to payment-page scripts and headers are detected | [3.1](#31-pin-the-sift-script-version), [5.1](#51-test-every-release-with-planted-text) |

---

## Appendix A: Main Fields the Web Script Sends

Read from Sift's published script, version 122, on 2027-01-01, and checked again on 2027-01-02. Sift does not document these names, and any version can change them. The table lists the main fields, not all of them.

| Field | Meaning | Limit |
|-------|---------|-------|
| `t` | Page title | 100 characters |
| `u` | Page address, after query redaction | 200 characters |
| `rf` | Referrer of the top window, parent frame or page, after query redaction | 200 characters |
| `bk` | Your beacon key | |
| `ui` | The user ID you set, as you set it | |
| `S` | Session ID, hashed in the browser | |
| `uu` | Visitor ID from the `__ssid` cookie, which lasts four years | |
| `h`, `l` | Site host name and browser language | |
| `ua`, `bn` | User agent and browser name | |
| `sw`, `sh`, `cd`, `ow`, `oh` | Screen, color depth and window size | |
| `cf`, `f…` | Canvas hash and a set of fingerprint signals, such as time zone, graphics and audio support | |
| `inc`, `ab`, `wd`, `npe` | Private browsing, ad blocker, automation and notification permission | |
| `tl`, `tr`, `ts`, `tb` | Signs that browser values were altered | |

Also in the same request, as read on 2027-01-02: `cs` (character set), `P` (partner user ID, set by the undocumented `_setPartnerUserId`), `nm` and `mh` (count and hash of MIME types), `np` and `ph` (count and hash of plugins), `p` (platform), `to` and `d` (time-zone offset and daylight saving), `ce` (cookies enabled), `dt` (Do Not Track), `tp` (touch points), `ol` (online), `pr`, `ps` and `vd` (browser product and vendor), `hc` (processor cores), `je` (Java enabled), `ss`, `ls`, `in` and `db` (which kinds of storage are available), `cp` (processor class), `pri` (priority), `sri`, `pf` (page timing), and about 25 more `f…` signals, such as graphics card, device memory, color range, contrast, HDR, touch, languages, time zone, math results and processor architecture. When you set no session ID, `S` is a hash of the visitor ID instead. The filter in 1.3 drops all of these unless you name them.

Commands the script accepts: `_setAccount`, `_setUserId`, `_setSessionId`, `_setRedactedQueryParams`, `_setCookieDomain`, `_setPriority` and `_trackPageview`. Two more, `_setTrackerUrl` and `_setPartnerUserId`, appear in the code but were not found in the documentation, so this guide does not rely on them.

## Appendix B: Edition and Tier Compatibility

| Capability | Availability |
|------------|--------------|
| JavaScript snippet, mobile SDKs, Events API, restricted keys, webhook signatures | Documented without a stated plan limit |
| Privacy Rights API | "Available to a limited list of customers" |
| SAML single sign-on, custom roles | Documented in Sift's help articles. The single sign-on article states no plan requirement (2027-01-02). Plan limits not confirmed with Sift |
| Sift MCP | Documented. Plan limits not confirmed |

## Appendix C: References

**Official Sift Documentation:**
- [Developer documentation](https://developers.sift.com/docs)
- [Authentication and API key scopes](https://developers.sift.com/docs/curl/apis-overview/authentication)
- [Sift MCP](https://developers.sift.com/docs/curl/mcp/overview)
- [JavaScript snippet](https://developers.sift.com/docs/curl/javascript-api/overview)
- [Events API](https://developers.sift.com/docs/curl/events-api/overview)
- [Privacy Rights API](https://developers.sift.com/docs/curl/privacy-rights-api/overview)
- [iOS SDK](https://github.com/SiftScience/sift-ios), [Android SDK](https://github.com/SiftScience/sift-android) and [React Native SDK](https://github.com/SiftScience/sift-react-native)
- [Python library](https://github.com/SiftScience/sift-python) and [Java library](https://github.com/SiftScience/sift-java)

**Sift Legal and Privacy:**
- [Service Privacy Notice](https://sift.com/legal-and-compliance/service-privacy-notice/) (last updated December 22, 2026)
- [Terms of Service](https://sift.com/legal-and-compliance/tos/) (last updated April 20, 2026)
- [Trust and Safety Security](https://sift.com/legal-and-compliance/trust-and-safety-security/) (SOC 2 Type II and ISO 27001). To report a vulnerability, it says to email Sift's Security Team at security@sift.com, following the guidelines on that page (read 2027-01-02)

**Sift Help Center (readable without a customer login, read 2027-01-02):**
- [Configuring Single Sign-On](https://siftscience.zendesk.com/hc/en-us/articles/360024204413-Configuring-Single-Sign-On)
- [Setting User Roles & Permissions](https://siftscience.zendesk.com/hc/en-us/articles/360019939274-Setting-User-Roles-Permissions)
- [How do I enable two-factor authentication?](https://siftscience.zendesk.com/hc/en-us/articles/205387088-How-do-I-enable-two-factor-authentication)

**Security and Privacy Incidents:**
- [Anthropic notice on data shared with Sift](https://support.claude.com/en/articles/19350237-chat-titles-and-location-data-erroneously-shared-with-our-fraud-prevention-provider). The page gives no publication date; the data it describes runs to December 2026. This concerns what a customer sent, not a breach of Sift
- No public breach of Sift's own platform was found in the sources read for this draft. That search was limited and does not establish that none happened

**Baselines:** No CIS Benchmark, DISA STIG or CISA SCuBA baseline for Sift was found in this pass.

---

## Changelog

| Date | Version | Maturity | Changes | Author |
|------|---------|----------|---------|--------|
| 2027-01-02 | 0.2.0 | ai-drafted | [SECURITY] Corrected the claim that Sift's single sign-on, roles and two-factor help articles need a customer login: all three are public, and 2.1 and 2.2 now follow them, with their last-updated dates. Replaced the wrong claim that offboarding in the identity provider ends console access: Sift sessions last up to a week and there is no automatic deprovisioning, so 2.1 adds removal on the Team page. Listed all four identity-provider guides, SSO exceptions, the sandbox limit, the 2FA scope and that its codes can be phished. Added the twelve restricted-key scopes to 2.3 (Global Profile rated high), the missing IP allowlisting and Sift's internal SIEM to section 2, Sift's vulnerability contact to Appendix C, and a list of what remains untested without a live Sift account. Fixed code that let data through after a line-by-line review: nested-field filters and checks in 1.5 and 1.6 now compare key by key, so a key holding a dot or an empty key no longer passes; the 1.3 worker now covers every Sift host however its address is written, sends beacons only to the exact https beacon address with no login, treats `;` as a field separator and waits for the filter itself; 1.2 withholds page views with unapproved query names (split on `;` as well as `&`) or a referrer with a fragment, a login or an unreadable address; the CSP audit counts `'strict-dynamic'`, http, trailing-dot and port forms (port 443 in any spelling, not 80 and not a number that overflows), every policy header and redirects; the deletion script trims Windows line endings; the API scripts and relay refuse non-HTTPS addresses, and the relay now uses the same strict address rule as the scripts. Monitoring checks now judge freshness by the clock, count every row, catch more encodings and location names, fail on any address not written the way a browser records it (no scheme, scheme-relative, upper case, trailing dots, percent-encoding, full-width, ideographic or ignored characters, backslashes, odd slashes, spaces, a fragment, or a form Python cannot parse), match field and query names exactly as written, read every Sift request, not only those ending in `.gif` or `.js`, and report a leak even when the capture is old or has no page view. The 1.2 page script also refuses a login or a bare `#` in the page address or referrer and a `;` in the query, and matches query names exactly as written. In 1.1, 4.2 and 1.6 a missing page visit, an archive inside the copy or a key left in the capture no longer hides a failure found elsewhere. Added internal-tool, opaque user ID, Integration Health and webhook receiver steps, Sift's API limits in 4.1, the omitted script fields in Appendix A, and corrected the MCP, screen-name and framework mapping wording. Still tested against local stand-ins only. | Claude Code (Opus 5.5) |
| 2027-01-01 | 0.1.0 | ai-drafted | Initial draft. Fifteen controls, led by limits on what the web snippet, mobile SDKs and Events API send. Code packs for page, field and event allowlists, mobile location, script pinning, webhook checks and the Privacy Rights API, with twelve monitoring checks. Tested against local stand-ins only. Single sign-on and role steps are unconfirmed because Sift's articles need a customer login. | Claude Code |

---

## Contributing

Found an issue or want to improve this guide?

- **Report outdated information:** [Open an issue](https://github.com/grcengineering/how-to-harden/issues) with tag `content-outdated`
- **Propose new controls:** [Open an issue](https://github.com/grcengineering/how-to-harden/issues) with tag `new-control`
- **Submit improvements:** See [Contributing Guide](/contributing/)
