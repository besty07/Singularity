export type Lang = "en" | "hi" | "mr";
export const LANGS: { id: Lang; label: string }[] = [
  { id: "en", label: "EN" },
  { id: "hi", label: "हिं" },
  { id: "mr", label: "मरा" },
];

const en = {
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
  usually: "usually", away: "away", language: "Language",
  generalError: "Something went wrong. Please try again.",
};
export type Key = keyof typeof en;
type Dict = Record<Key, string>;

const hi: Dict = {
  whatHappened: "क्या हुआ?",
  heart: "दिल का दौरा", stroke: "स्ट्रोक", accident: "दुर्घटना", pregnancy: "गर्भावस्था", breathing: "सांस की तकलीफ", other: "अन्य",
  decisionSupport: "केवल निर्णय सहायता। अंतिम निर्णय क्रू का है।",
  simulated: "सिम्युलेटेड डेटा",
  go: "चलो", switch: "बदलें", arrived: "पहुंच गए",
  otherOptions: "अन्य विकल्प", min: "मिनट", km: "किमी",
  goHere: "इस अस्पताल जाएँ",
  online: "जुड़ा हुआ", offline: "सिग्नल नहीं", offlineHint: "सहेजा रूट", syncing: "अपडेट हो रहा है…", estimated: "मोटा अनुमान",
  trustHigh: "लगभग निश्चित तैयार", trustMed: "शायद तैयार", trustLow: "पक्का नहीं: पहले फ़ोन करें",
  dataLive: "अस्पताल से सीधा", dataStaff: "स्टाफ़ द्वारा पुष्टि", dataEst: "पुराने आँकड़ों से अनुमान",
  routeRisk: "आगे जलभराव", stabiliseFirst: "पहले मरीज़ को स्थिर करें",
  hospitalNotified: "अस्पताल को पता है आप आ रहे हैं", waitingHospital: "अस्पताल की पुष्टि का इंतज़ार",
  hospitalSilent: "अस्पताल का जवाब नहीं आया। चलते रहें।", offlineStatus: "सिग्नल नहीं। सहेजे रूट पर चलें; बाद में अपडेट होगा।",
  addVitals: "मरीज़ के वाइटल्स जोड़ें", hr: "दिल की धड़कन", spo2: "ऑक्सीजन स्तर", sbp: "ब्लड प्रेशर (ऊपरी)", gcs: "होश का स्तर (GCS)",
  send: "अस्पताल को भेजें", close: "बंद करें",
  vitalsSent: "वाइटल्स अस्पताल के लिए सहेजे गए", arrivedTitle: "मरीज़ सौंप दिया गया", newCase: "नया केस शुरू करें",
  loadingRec: "सबसे अच्छा अस्पताल खोज रहे हैं…", tryAgain: "फिर कोशिश करें",
  noCachedRec: "सिग्नल नहीं और कुछ सहेजा नहीं। निकटतम इमरजेंसी में जाएँ।",
  serverSlow: "धीमा कनेक्शन: पिछला सुझाव दिखा रहे हैं।",
  swap: "चुनने के लिए टैप करें", ambulance: "एम्बुलेंस", gps: "GPS लोकेशन", lastKnown: "आखिरी ज्ञात स्थान",
  demoStart: "डेमो यहाँ से शुरू करें…", changeAmbulance: "एम्बुलेंस बदलें",
  usually: "आमतौर पर", away: "दूर", language: "भाषा",
  generalError: "कुछ गड़बड़ हुई। कृपया फिर कोशिश करें।",
};

const mr: Dict = {
  whatHappened: "काय झाले?",
  heart: "हृदयविकाराचा झटका", stroke: "स्ट्रोक", accident: "अपघात", pregnancy: "गर्भावस्था", breathing: "श्वास घेण्यास त्रास", other: "इतर",
  decisionSupport: "फक्त निर्णय सहाय्य. अंतिम निर्णय क्रूचा.",
  simulated: "सिम्युलेटेड डेटा",
  go: "चला", switch: "बदला", arrived: "पोहोचलो",
  otherOptions: "इतर पर्याय", min: "मिनिट", km: "किमी",
  goHere: "या रुग्णालयात जा",
  online: "जोडलेले", offline: "सिग्नल नाही", offlineHint: "जतन केलेला मार्ग", syncing: "अपडेट होत आहे…", estimated: "ढोबळ अंदाज",
  trustHigh: "जवळजवळ नक्की तयार", trustMed: "बहुधा तयार", trustLow: "खात्री नाही: आधी फोन करा",
  dataLive: "रुग्णालयाकडून थेट", dataStaff: "स्टाफकडून पुष्टी", dataEst: "जुन्या आकड्यांवरून अंदाज",
  routeRisk: "पुढे पाणी साचले", stabiliseFirst: "आधी रुग्णाला स्थिर करा",
  hospitalNotified: "रुग्णालयाला माहीत आहे तुम्ही येत आहात", waitingHospital: "रुग्णालयाच्या पुष्टीची प्रतीक्षा",
  hospitalSilent: "रुग्णालयाचे उत्तर नाही. पुढे चला.", offlineStatus: "सिग्नल नाही. जतन केलेल्या मार्गावर चला; नंतर अपडेट होईल.",
  addVitals: "रुग्णाचे व्हायटल्स जोडा", hr: "हृदयाचे ठोके", spo2: "ऑक्सिजन पातळी", sbp: "रक्तदाब (वरचा)", gcs: "शुद्धीची पातळी (GCS)",
  send: "रुग्णालयाला पाठवा", close: "बंद करा",
  vitalsSent: "व्हायटल्स रुग्णालयासाठी जतन", arrivedTitle: "रुग्ण हस्तांतरित", newCase: "नवीन केस सुरू करा",
  loadingRec: "सर्वोत्तम रुग्णालय शोधत आहे…", tryAgain: "पुन्हा प्रयत्न करा",
  noCachedRec: "सिग्नल नाही आणि काही जतन नाही. जवळच्या इमर्जन्सीला जा.",
  serverSlow: "संथ कनेक्शन: मागील सूचना दाखवत आहे.",
  swap: "निवडण्यासाठी टॅप करा", ambulance: "रुग्णवाहिका", gps: "GPS स्थान", lastKnown: "शेवटचे ज्ञात ठिकाण",
  demoStart: "डेमो येथून सुरू करा…", changeAmbulance: "रुग्णवाहिका बदला",
  usually: "साधारणपणे", away: "अंतरावर", language: "भाषा",
  generalError: "काहीतरी चुकले. कृपया पुन्हा प्रयत्न करा.",
};

export const dictionaries: Record<Lang, Dict> = { en, hi, mr };

export function translate(lang: Lang, key: Key): string {
  return dictionaries[lang][key] ?? dictionaries.en[key];
}
