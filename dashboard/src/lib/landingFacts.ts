// The figures the landing page shows. landingFacts.test.ts recomputes each one from the
// files in public/data that the console plays, so the page cannot drift from the map.
export const LANDING_FACTS = {
  sites: 229,
  sensors: 414,
  landSensors: 199,
  seaSensors: 215,
  // seconds between the console's first alert for a drone and that drone reaching its site
  tulceaAlertLead_s: 97,
  constantaAlertLead_s: 271,
  midiaAlertLead_s: 79,
} as const;
