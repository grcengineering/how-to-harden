// HTH Pack Contract: v1
//   control: sift-1.4
//   guide: https://howtoharden.com/guides/sift/#14-turn-off-mobile-location-and-name-your-screens
//   profile: L1
//   mode: mutating (starts the SDK, which uploads device data)
//   requires: sift-react-native 2.0.0 or later
// =============================================================================
// HTH Sift Control 1.4: Turn Off Mobile Location and Name Your Screens
// Profile Level: L1 (Crawl)
// Frameworks: NIST SI-12, PT-2, CM-6
// setSiftConfig and setPageName (read 2027-01-01):
//   https://github.com/SiftScience/sift-react-native
// The README's own example passes false here, which ALLOWS location collection.
// Native apps: iOS  sift.disallowCollectingLocationData = YES, on every launch
//              Android  Sift.Config.Builder().withDisallowLocationCollection(true)
// =============================================================================

// HTH Guide Excerpt: begin react-native-location-off
import { Platform } from 'react-native';
import Sift from 'sift-react-native';

const DISALLOW_LOCATION = true; // true = location is NOT collected
const SCREEN_NAMES = new Set(['signup', 'login', 'checkout']);

// Call once at every app start, before any screen renders.
export function startSift(accountId, beaconKey) {
  Sift.setSiftConfig(
    accountId,
    beaconKey,
    DISALLOW_LOCATION,
    Platform.OS === 'ios'
      ? 'https://api3.siftscience.com/v3/accounts/%@/mobile_events'
      : 'https://api3.siftscience.com/v3/accounts/%s/mobile_events',
  );
}

// Send a fixed screen name. Never pass a route, a record title or user text.
export function reportScreen(name) {
  Sift.setPageName(SCREEN_NAMES.has(name) ? name : 'other');
}
// HTH Guide Excerpt: end react-native-location-off
