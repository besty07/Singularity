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
  simulated: "SIMULATED DATA",
  go: "GO", switch: "SWITCH", arrived: "ARRIVED", accept: "ACCEPT", cantTake: "CAN'T TAKE",
  otherOptions: "Other options", min: "min", km: "km",
  goHere: "Go here",
  online: "ONLINE", offline: "OFFLINE", syncing: "SYNCING", routeCached: "route cached", estimated: "ESTIMATED",
  confidence: "Confidence", high: "High", medium: "Medium", low: "Low",
  live: "LIVE", confirmed: "CONFIRMED", predicted: "PREDICTED",
  verifyByPhone: "Verify by phone", routeRisk: "ROUTE RISK", stabiliseFirst: "STABILISE FIRST",
  hospitalNotified: "Hospital notified. Team ready.", waitingHospital: "Waiting for hospital",
  hospitalSilent: "Hospital has not responded. Keep going.", offlineStatus: "Offline: route cached. Updates will sync.",
  addVitals: "Add vitals", hr: "Heart rate", spo2: "SpO2", sbp: "Systolic BP", gcs: "GCS", send: "Send", close: "Close",
  vitalsSent: "Vitals queued", arrivedTitle: "Handed over", newCase: "New case",
  loadingRec: "Finding the best hospital…", tryAgain: "Try again",
  noCachedRec: "No connection and no saved recommendation. Head to the nearest emergency department.",
  serverSlow: "Server is slow: showing your last recommendation.",
  swap: "Tap to choose", ambulance: "Ambulance", location: "Location", gps: "GPS", lastKnown: "Last known",
  demoStart: "Demo start points", changeAmbulance: "Change ambulance",
  pickAmbulance: "Pick your ambulance", language: "Language", etaBand: "likely", away: "away",
  generalError: "Something went wrong. Please try again.",
};
export type Key = keyof typeof en;
type Dict = Record<Key, string>;

const hi: Dict = {
  whatHappened: "क्या हुआ?",
  heart: "दिल का दौरा", stroke: "स्ट्रोक", accident: "दुर्घटना", pregnancy: "गर्भावस्था", breathing: "सांस की तकलीफ", other: "अन्य",
  decisionSupport: "केवल निर्णय सहायता। अंतिम निर्णय क्रू का है।",
  simulated: "सिम्युलेटेड डेटा",
  go: "चलो", switch: "बदलें", arrived: "पहुंच गए", accept: "स्वीकार", cantTake: "नहीं ले सकते",
  otherOptions: "अन्य विकल्प", min: "मिनट", km: "किमी",
  goHere: "यहाँ जाएँ",
  online: "ऑनलाइन", offline: "ऑफ़लाइन", syncing: "सिंक हो रहा है", routeCached: "रूट सहेजा गया", estimated: "अनुमानित",
  confidence: "भरोसा", high: "उच्च", medium: "मध्यम", low: "कम",
  live: "लाइव", confirmed: "पुष्टि", predicted: "अनुमानित",
  verifyByPhone: "फ़ोन से पुष्टि करें", routeRisk: "रूट जोखिम", stabiliseFirst: "पहले स्थिर करें",
  hospitalNotified: "अस्पताल को सूचना दी गई। टीम तैयार।", waitingHospital: "अस्पताल का इंतज़ार",
  hospitalSilent: "अस्पताल ने जवाब नहीं दिया। चलते रहें।", offlineStatus: "ऑफ़लाइन: रूट सहेजा गया। बाद में सिंक होगा।",
  addVitals: "वाइटल्स जोड़ें", hr: "हृदय गति", spo2: "SpO2", sbp: "सिस्टोलिक BP", gcs: "GCS", send: "भेजें", close: "बंद करें",
  vitalsSent: "वाइटल्स कतार में", arrivedTitle: "सौंप दिया", newCase: "नया केस",
  loadingRec: "सबसे अच्छा अस्पताल खोज रहे हैं…", tryAgain: "फिर कोशिश करें",
  noCachedRec: "कनेक्शन नहीं है और कोई सहेजी सिफ़ारिश नहीं। निकटतम आपातकालीन विभाग जाएँ।",
  serverSlow: "सर्वर धीमा है: पिछली सिफ़ारिश दिखा रहे हैं।",
  swap: "चुनने के लिए टैप करें", ambulance: "एम्बुलेंस", location: "स्थान", gps: "GPS", lastKnown: "आखिरी ज्ञात",
  demoStart: "डेमो शुरुआती बिंदु", changeAmbulance: "एम्बुलेंस बदलें",
  pickAmbulance: "अपनी एम्बुलेंस चुनें", language: "भाषा", etaBand: "संभावित", away: "दूर",
  generalError: "कुछ गड़बड़ हुई। कृपया फिर कोशिश करें।",
};

const mr: Dict = {
  whatHappened: "काय झाले?",
  heart: "हृदयविकाराचा झटका", stroke: "स्ट्रोक", accident: "अपघात", pregnancy: "गर्भावस्था", breathing: "श्वास घेण्यास त्रास", other: "इतर",
  decisionSupport: "फक्त निर्णय सहाय्य. अंतिम निर्णय क्रूचा.",
  simulated: "सिम्युलेटेड डेटा",
  go: "चला", switch: "बदला", arrived: "पोहोचलो", accept: "स्वीकारा", cantTake: "घेऊ शकत नाही",
  otherOptions: "इतर पर्याय", min: "मिनिट", km: "किमी",
  goHere: "येथे जा",
  online: "ऑनलाइन", offline: "ऑफलाइन", syncing: "सिंक होत आहे", routeCached: "मार्ग जतन", estimated: "अंदाजे",
  confidence: "विश्वास", high: "उच्च", medium: "मध्यम", low: "कमी",
  live: "लाइव्ह", confirmed: "पुष्टी", predicted: "अंदाजित",
  verifyByPhone: "फोनवर खात्री करा", routeRisk: "मार्ग धोका", stabiliseFirst: "आधी स्थिर करा",
  hospitalNotified: "रुग्णालयाला कळवले. टीम तयार.", waitingHospital: "रुग्णालयाची प्रतीक्षा",
  hospitalSilent: "रुग्णालयाने उत्तर दिले नाही. पुढे चला.", offlineStatus: "ऑफलाइन: मार्ग जतन. नंतर सिंक होईल.",
  addVitals: "व्हायटल्स जोडा", hr: "हृदयगती", spo2: "SpO2", sbp: "सिस्टोलिक BP", gcs: "GCS", send: "पाठवा", close: "बंद करा",
  vitalsSent: "व्हायटल्स रांगेत", arrivedTitle: "हस्तांतरित", newCase: "नवीन केस",
  loadingRec: "सर्वोत्तम रुग्णालय शोधत आहे…", tryAgain: "पुन्हा प्रयत्न करा",
  noCachedRec: "कनेक्शन नाही आणि जतन केलेली शिफारस नाही. जवळच्या आपत्कालीन विभागात जा.",
  serverSlow: "सर्व्हर संथ आहे: मागील शिफारस दाखवत आहे.",
  swap: "निवडण्यासाठी टॅप करा", ambulance: "रुग्णवाहिका", location: "ठिकाण", gps: "GPS", lastKnown: "शेवटचे ज्ञात",
  demoStart: "डेमो सुरुवात बिंदू", changeAmbulance: "रुग्णवाहिका बदला",
  pickAmbulance: "तुमची रुग्णवाहिका निवडा", language: "भाषा", etaBand: "संभाव्य", away: "अंतरावर",
  generalError: "काहीतरी चुकले. कृपया पुन्हा प्रयत्न करा.",
};

export const dictionaries: Record<Lang, Dict> = { en, hi, mr };

export function translate(lang: Lang, key: Key): string {
  return dictionaries[lang][key] ?? dictionaries.en[key];
}
