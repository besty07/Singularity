/** All user-facing crew strings (English only). */
export const en = {
  whatHappened: "What happened?",
  heart: "Heart attack", stroke: "Stroke", accident: "Accident", pregnancy: "Pregnancy", breathing: "Breathing", other: "Other",
  decisionSupport: "Decision support only. Crew judgement prevails.",
  simulated: "Simulated data",
  go: "GO", switch: "SWITCH", arrived: "ARRIVED",
  otherOptions: "Other options", min: "min", km: "km",
  goHere: "Go to this hospital",
  online: "Connected", offline: "No signal", offlineHint: "saved route", syncing: "Catching up…", estimated: "Rough estimate",
  trustHigh: "Very likely ready", trustMed: "Probably ready", trustLow: "Not sure: call ahead",
  dataLive: "live from the hospital", dataStaff: "confirmed by staff", dataEst: "estimated from past patterns",
  routeRisk: "Flooded roads ahead", stabiliseFirst: "Stabilise first",
  hospitalNotified: "The hospital knows you're coming", waitingHospital: "Waiting for the hospital to confirm",
  hospitalSilent: "No reply from the hospital yet. Keep going.", offlineStatus: "No signal. Following the saved route; updates sync later.",
  addVitals: "Add patient vitals", hr: "Heart rate", spo2: "Oxygen level", sbp: "Blood pressure (top)", gcs: "Alertness (GCS)",
  send: "Send to hospital", close: "Close",
  vitalsSent: "Vitals saved for the hospital", arrivedTitle: "Patient handed over", newCase: "Start a new case",
  loadingRec: "Finding the best hospital…", tryAgain: "Try again",
  noCachedRec: "No signal and nothing saved. Head to the nearest emergency room.",
  serverSlow: "Slow connection: showing your last suggestion.",
  swap: "Tap to choose", ambulance: "Ambulance", gps: "GPS location", lastKnown: "Last known position",
  demoStart: "Start the demo from…", changeAmbulance: "Change ambulance",
  usually: "usually", away: "away",
  generalError: "Something went wrong. Please try again.",
};
export type Key = keyof typeof en;

export function t(key: Key): string {
  return en[key];
}
