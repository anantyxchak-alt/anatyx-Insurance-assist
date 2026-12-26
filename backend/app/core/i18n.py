"""Deterministic Regional Language Templates (NO LLM math translation).

Translates status labels, plain-English verdict summaries, KPI headings, and
disclaimers into English, Tamil, Hindi, Telugu, Kannada, and Malayalam while
keeping every rupee figure and clause code 100% verbatim from the rules engine.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any


SUPPORTED_LANGUAGES: list[dict[str, str]] = [
    {"code": "en", "name": "English", "native_name": "English"},
    {"code": "ta", "name": "Tamil", "native_name": "தமிழ்"},
    {"code": "hi", "name": "Hindi", "native_name": "हिन्दी"},
    {"code": "te", "name": "Telugu", "native_name": "తెలుగు"},
    {"code": "kn", "name": "Kannada", "native_name": "ಕನ್ನಡ"},
    {"code": "ml", "name": "Malayalam", "native_name": "മലയാളം"},
]

_PACKS: dict[str, dict[str, str]] = {
    "en": {
        "likely_covered": "Likely Covered",
        "likely_not_covered": "Likely Not Covered",
        "needs_checking": "Needs Checking",
        "summary_total_billed": "Total Billed",
        "summary_likely_covered": "Likely Covered",
        "summary_likely_cut": "Likely Cut",
        "summary_needs_checking": "Needs Checking",
        "disclaimer": (
            "Estimated analysis for informational purposes only. This is NOT an insurer "
            "claim decision, legal advice, or medical advice. Always verify final coverage "
            "with your insurer or TPA."
        ),
        "rule_daily_room_cap": "Room rent capped at the policy daily limit ({clause}). Covered: ₹{covered}, Cut: ₹{cut}.",
        "rule_daily_icu_cap": "ICU charge capped at the policy daily limit ({clause}). Covered: ₹{covered}, Cut: ₹{cut}.",
        "rule_proportionate_deduction": "Proportionate deduction applied because room rent exceeded the daily cap ({clause}). Covered: ₹{covered}, Cut: ₹{cut}.",
        "rule_exclusion": "Excluded under policy clause {clause} unless an active waiver rider applies. Cut: ₹{cut}.",
        "rule_consumables_rider_waiver": "Covered because your Consumables Waiver Rider overrides exclusion {clause}. Covered: ₹{covered}.",
        "rule_fixed_cost_exempt": "Fixed-MRP medical implant is exempt from proportionate deduction ({clause}). Covered: ₹{covered}.",
        "rule_disease_sublimit": "Disease-wise sub-limit applied ({clause}). Covered: ₹{covered}, Cut: ₹{cut}.",
        "rule_waiting_period_active": "Waiting period is not yet complete ({clause}). Likely cut: ₹{cut}.",
        "rule_ped_waiting_period": "Pre-existing condition waiting period is not yet complete ({clause}). Likely cut: ₹{cut}.",
        "rule_package_rate_cap": "Procedure capped at the agreed package rate ({clause}). Covered: ₹{covered}, Cut: ₹{cut}.",
        "rule_standard_covered": "Appears admissible under {clause}, subject to deductible, co-pay, and remaining sum insured.",
        "rule_fallback_needs_checking": "Cannot confirm automatically — please verify with your insurer or TPA. Amount: ₹{needs}.",
    },
    "ta": {
        "likely_covered": "காப்பீட்டில் அடங்கும் வாய்ப்பு",
        "likely_not_covered": "கழிக்கப்படும் வாய்ப்பு",
        "needs_checking": "சரிபார்க்க வேண்டும்",
        "summary_total_billed": "மொத்த பில்",
        "summary_likely_covered": "கிடைக்கும் தொகை (மதிப்பீடு)",
        "summary_likely_cut": "கழிக்கப்படும் தொகை",
        "summary_needs_checking": "சரிபார்க்க வேண்டியது",
        "disclaimer": (
            "இது தகவல் மதிப்பீடு மட்டுமே; காப்பீட்டு நிறுவனத்தின் இறுதி முடிவு, சட்ட ஆலோசனை "
            "அல்லது மருத்துவ ஆலோசனை அல்ல. இறுதித் தொகையை உங்கள் காப்பீட்டாளர் / TPA-உடன் உறுதிப்படுத்தவும்."
        ),
        "rule_daily_room_cap": "அறை வாடகை கொள்கை வரம்பிற்கு உட்பட்டது ({clause}). காப்பீடு: ₹{covered}, கழிவு: ₹{cut}.",
        "rule_daily_icu_cap": "ICU கட்டணம் கொள்கை தினசரி வரம்பிற்கு உட்பட்டது ({clause}). காப்பீடு: ₹{covered}, கழிவு: ₹{cut}.",
        "rule_proportionate_deduction": "அறை வாடகை வரம்பை மீறியதால் விகிதாச்சாரக் கழிவு ({clause}). காப்பீடு: ₹{covered}, கழிவு: ₹{cut}.",
        "rule_exclusion": "{clause} பிரிவின் கீழ் விலக்கப்பட்டது (ரைடர் இல்லையெனில்). கழிவு: ₹{cut}.",
        "rule_consumables_rider_waiver": "நுகர்பொருள் ரைடர் உள்ளதால் {clause} விலக்கு தள்ளுபடி செய்யப்பட்டது. காப்பீடு: ₹{covered}.",
        "rule_fixed_cost_exempt": "நிலையான விலை மருத்துவ உபகரணத்திற்கு விகிதாச்சாரக் கழிவு இல்லை ({clause}). காப்பீடு: ₹{covered}.",
        "rule_disease_sublimit": "நோய் வாரியான துணை வரம்பு பொருந்தும் ({clause}). காப்பீடு: ₹{covered}, கழிவு: ₹{cut}.",
        "rule_waiting_period_active": "காத்திருப்பு காலம் இன்னும் முடியவில்லை ({clause}). கழிவு: ₹{cut}.",
        "rule_ped_waiting_period": "முன்பே உள்ள நோய்க்கான காத்திருப்பு காலம் முடியவில்லை ({clause}). கழிவு: ₹{cut}.",
        "rule_package_rate_cap": "ஒப்புக்கொண்ட தொகுப்பு கட்டண வரம்பு பொருந்தும் ({clause}). காப்பீடு: ₹{covered}, கழிவு: ₹{cut}.",
        "rule_standard_covered": "{clause} பிரிவின் கீழ் ஏற்கப்படும் வாய்ப்பு உள்ளது (கழித்தல், இணை-செலுத்துதல், மீதமுள்ள தொகைக்கு உட்பட்டது).",
        "rule_fallback_needs_checking": "தானாக உறுதிப்படுத்த முடியவில்லை — காப்பீட்டாளர் / TPA-உடன் சரிபார்க்கவும். தொகை: ₹{needs}.",
    },
    "hi": {
        "likely_covered": "कवर होने की संभावना",
        "likely_not_covered": "कटौती की संभावना",
        "needs_checking": "जाँच आवश्यक",
        "summary_total_billed": "कुल बिल",
        "summary_likely_covered": "संभावित कवर",
        "summary_likely_cut": "संभावित कटौती",
        "summary_needs_checking": "जाँच हेतु राशि",
        "disclaimer": (
            "यह केवल जानकारी के लिए अनुमानित विश्लेषण है। यह बीमा कंपनी का अंतिम निर्णय, कानूनी "
            "या चिकित्सीय सलाह नहीं है। कृपया अंतिम राशि की पुष्टि अपने बीमाकर्ता / TPA से करें।"
        ),
        "rule_daily_room_cap": "कमरे का किराया पॉलिसी की दैनिक सीमा के अधीन है ({clause})। कवर: ₹{covered}, कटौती: ₹{cut}।",
        "rule_daily_icu_cap": "ICU शुल्क पॉलिसी की दैनिक सीमा के अधीन है ({clause})। कवर: ₹{covered}, कटौती: ₹{cut}।",
        "rule_proportionate_deduction": "अधिक किराये के कमरे के कारण आनुपातिक कटौती लागू हुई ({clause})। कवर: ₹{covered}, कटौती: ₹{cut}।",
        "rule_exclusion": "पॉलिसी खंड {clause} के तहत बहिष्कृत (जब तक राइडर सक्रिय न हो)। कटौती: ₹{cut}।",
        "rule_consumables_rider_waiver": "कंज्यूमेबल्स राइडर सक्रिय होने से {clause} की छूट मिली। कवर: ₹{covered}।",
        "rule_fixed_cost_exempt": "फिक्स्ड-MRP इम्प्लांट पर आनुपातिक कटौती लागू नहीं होती ({clause})। कवर: ₹{covered}।",
        "rule_disease_sublimit": "बीमारी-वार उप-सीमा लागू हुई ({clause})। कवर: ₹{covered}, कटौती: ₹{cut}।",
        "rule_waiting_period_active": "प्रतीक्षा अवधि अभी पूरी नहीं हुई है ({clause})। कटौती: ₹{cut}।",
        "rule_ped_waiting_period": "पहले से मौजूद बीमारी की प्रतीक्षा अवधि पूरी नहीं हुई ({clause})। कटौती: ₹{cut}।",
        "rule_package_rate_cap": "स्वीकृत पैकेज दर सीमा लागू हुई ({clause})। कवर: ₹{covered}, कटौती: ₹{cut}।",
        "rule_standard_covered": "{clause} के अंतर्गत मान्य होने की संभावना (डिडक्टिबल, को-पे और शेष बीमा राशि के अधीन)।",
        "rule_fallback_needs_checking": "स्वतः पुष्टि नहीं हो सकी — कृपया बीमाकर्ता / TPA से जाँचें। राशि: ₹{needs}।",
    },
    "te": {
        "likely_covered": "కవర్ అయ్యే అవకాశం",
        "likely_not_covered": "తగ్గింపు అవకాశం",
        "needs_checking": "తనిఖీ అవసరం",
        "summary_total_billed": "మొత్తం బిల్లు",
        "summary_likely_covered": "అంచనా కవర్",
        "summary_likely_cut": "అంచనా తగ్గింపు",
        "summary_needs_checking": "తనిఖీ చేయాల్సినవి",
        "disclaimer": (
            "ఇది సమాచారం కోసం మాత్రమే అంచనా విశ్లేషణ. ఇది బీమా సంస్థ నిర్ణయం, న్యాయ లేదా వైద్య సలహా కాదు. "
            "దయచేసి తుది మొత్తాన్ని మీ బీమా సంస్థ / TPA తో నిర్ధారించండి."
        ),
        "rule_daily_room_cap": "గది అద్దె రోజువారీ పరిమితికి లోబడి ఉంది ({clause}). కవర్: ₹{covered}, తగ్గింపు: ₹{cut}.",
        "rule_daily_icu_cap": "ICU ఛార్జీ రోజువారీ పరిమితికి లోబడి ఉంది ({clause}). కవర్: ₹{covered}, తగ్గింపు: ₹{cut}.",
        "rule_proportionate_deduction": "గది అద్దె పరిమితి మించినందున నిష్పత్తి తగ్గింపు వర్తిస్తుంది ({clause}). కవర్: ₹{covered}, తగ్గింపు: ₹{cut}.",
        "rule_exclusion": "{clause} ప్రకారం మినహాయించబడింది. తగ్గింపు: ₹{cut}.",
        "rule_consumables_rider_waiver": "కన్స్యూమబుల్స్ రైడర్ ఉన్నందున {clause} మినహాయింపు తొలగించబడింది. కవర్: ₹{covered}.",
        "rule_fixed_cost_exempt": "స్థిర-MRP ఇంప్లాంట్‌కు నిష్పత్తి తగ్గింపు వర్తించదు ({clause}). కవర్: ₹{covered}.",
        "rule_disease_sublimit": "వ్యాధి-వారీ సబ్-లిమిట్ వర్తిస్తుంది ({clause}). కవర్: ₹{covered}, తగ్గింపు: ₹{cut}.",
        "rule_waiting_period_active": "వెయిటింగ్ పీరియడ్ ఇంకా పూర్తి కాలేదు ({clause}). తగ్గింపు: ₹{cut}.",
        "rule_ped_waiting_period": "ముందుగా ఉన్న వ్యాధి వెయిటింగ్ పీరియడ్ పూర్తి కాలేదు ({clause}). తగ్గింపు: ₹{cut}.",
        "rule_package_rate_cap": "ప్యాకేజీ ధర పరిమితి వర్తిస్తుంది ({clause}). కవర్: ₹{covered}, తగ్గింపు: ₹{cut}.",
        "rule_standard_covered": "{clause} క్రింద కవర్ అయ్యే అవకాశం ఉంది.",
        "rule_fallback_needs_checking": "స్వయంగా నిర్ధారించలేము — బీమా సంస్థ / TPA తో తనిఖీ చేయండి. మొత్తం: ₹{needs}.",
    },
    "kn": {
        "likely_covered": "ಕವರ್ ಆಗುವ ಸಾಧ್ಯತೆ",
        "likely_not_covered": "ಕಡಿತವಾಗುವ ಸಾಧ್ಯತೆ",
        "needs_checking": "ಪರಿಶೀಲನೆ ಅಗತ್ಯ",
        "summary_total_billed": "ಒಟ್ಟು ಬಿಲ್",
        "summary_likely_covered": "ಅಂದಾಜು ಕವರ್",
        "summary_likely_cut": "ಅಂದಾಜು ಕಡಿತ",
        "summary_needs_checking": "ಪರಿಶೀಲಿಸಬೇಕಾದ ಮೊತ್ತ",
        "disclaimer": (
            "ಇದು ಮಾಹಿತಿಗಾಗಿ ಮಾತ್ರ ಅಂದಾಜು ವಿಶ್ಲೇಷಣೆ. ಇದು ವಿಮಾ ಸಂಸ್ಥೆಯ ಅಂತಿಮ ನಿರ್ಧಾರ, ಕಾನೂನು ಅಥವಾ ವೈದ್ಯಕೀಯ "
            "ಸಲಹೆಯಲ್ಲ. ಅಂತಿಮ ಮೊತ್ತವನ್ನು ವಿಮಾ ಸಂಸ್ಥೆ / TPA ನೊಂದಿಗೆ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ."
        ),
        "rule_daily_room_cap": "ಕೊಠಡಿ ಬಾಡಿಗೆ ದೈನಂದಿನ ಮಿತಿಗೆ ಒಳಪಟ್ಟಿದೆ ({clause}). ಕವರ್: ₹{covered}, ಕಡಿತ: ₹{cut}.",
        "rule_daily_icu_cap": "ICU ಶುಲ್ಕ ದೈನಂದಿನ ಮಿತಿಗೆ ಒಳಪಟ್ಟಿದೆ ({clause}). ಕವರ್: ₹{covered}, ಕಡಿತ: ₹{cut}.",
        "rule_proportionate_deduction": "ಕೊಠಡಿ ಬಾಡಿಗೆ ಮಿತಿ ಮೀರಿದ ಕಾರಣ ಅನುಪಾತದ ಕಡಿತ ({clause}). ಕವರ್: ₹{covered}, ಕಡಿತ: ₹{cut}.",
        "rule_exclusion": "{clause} ಅಡಿಯಲ್ಲಿ ಹೊರಗಿಡಲಾಗಿದೆ. ಕಡಿತ: ₹{cut}.",
        "rule_consumables_rider_waiver": "ಕನ್ಸ್ಯೂಮಬಲ್ಸ್ ರೈಡರ್ ಇರುವುದರಿಂದ {clause} ರಿಯಾಯಿತಿ ಸಿಕ್ಕಿದೆ. ಕವರ್: ₹{covered}.",
        "rule_fixed_cost_exempt": "ನಿಗದಿತ-MRP ಇಂಪ್ಲಾಂಟ್‌ಗೆ ಅನುಪಾತದ ಕಡಿತವಿಲ್ಲ ({clause}). ಕవర్: ₹{covered}.",
        "rule_disease_sublimit": "ರೋಗ-ವಾರು ಉಪ-ಮಿತಿ ಅನ್ವಯವಾಗಿದೆ ({clause}). ಕವರ್: ₹{covered}, ಕಡಿತ: ₹{cut}.",
        "rule_waiting_period_active": "ಕಾಯುವ ಅವಧಿ ಇನ್ನೂ ಮುಗಿದಿಲ್ಲ ({clause}). ಕಡಿತ: ₹{cut}.",
        "rule_ped_waiting_period": "ಮೊದಲಿನಿಂದ ಇರುವ ಕಾಯಿಲೆಯ ಕಾಯುವ ಅವಧಿ ಮುಗಿದಿಲ್ಲ ({clause}). ಕಡಿತ: ₹{cut}.",
        "rule_package_rate_cap": "ಪ್ಯಾಕೇಜ್ ದರ ಮಿತಿ ಅನ್ವಯವಾಗಿದೆ ({clause}). ಕವರ್: ₹{covered}, ಕಡಿತ: ₹{cut}.",
        "rule_standard_covered": "{clause} ಅಡಿಯಲ್ಲಿ ಕವರ್ ಆಗುವ ಸಾಧ್ಯತೆ ಇದೆ.",
        "rule_fallback_needs_checking": "ಸ್ವಯಂಚಾಲಿತವಾಗಿ ಖಚಿತಪಡಿಸಲಾಗುವುದಿಲ್ಲ — ವಿಮಾ ಸಂಸ್ಥೆ / TPA ನೊಂದಿಗೆ ಪರಿಶೀಲಿಸಿ. ಮೊತ್ತ: ₹{needs}.",
    },
    "ml": {
        "likely_covered": "കവർ ചെയ്യാൻ സാധ്യത",
        "likely_not_covered": "കിഴിവ് സാധ്യത",
        "needs_checking": "പരിശോധിക്കണം",
        "summary_total_billed": "ആകെ ബിൽ",
        "summary_likely_covered": "കവർ (ഏകദേശം)",
        "summary_likely_cut": "കിഴിവ് (ഏകദേശം)",
        "summary_needs_checking": "പരിശോധിക്കേണ്ട തുക",
        "disclaimer": (
            "ഇത് വിവരങ്ങൾക്കായി മാത്രമുള്ള ഏകദേശ വിശകലനമാണ്. ഇത് ഇൻഷുറൻസ് കമ്പനിയുടെ അന്തിമ തീരുമാനമോ "
            "നിയമപരമായ / വൈദ്യശാസ്ത്ര ഉപദേശമോ അല്ല. അന്തിമ തുക ഇൻഷുറർ / TPA-യുമായി ഉറപ്പാക്കുക."
        ),
        "rule_daily_room_cap": "റൂം വാടക ദൈനംദിന പരിധിക്ക് വിധേയമാണ് ({clause}). കവർ: ₹{covered}, കിഴിവ്: ₹{cut}.",
        "rule_daily_icu_cap": "ICU ചാർജ് ദൈനംദിന പരിധിക്ക് വിധേയമാണ് ({clause}). കവർ: ₹{covered}, കിഴിവ്: ₹{cut}.",
        "rule_proportionate_deduction": "റൂം വാടക പരിധി കവിഞ്ഞതിനാൽ ആനുപാതിക കിഴിവ് ({clause}). കവർ: ₹{covered}, കിഴിവ്: ₹{cut}.",
        "rule_exclusion": "{clause} പ്രകാരം ഒഴിവാക്കി. കിഴിവ്: ₹{cut}.",
        "rule_consumables_rider_waiver": "കൺസ്യൂമബിൾസ് റൈഡർ ഉള്ളതിനാൽ {clause} ഒഴിവാക്കൽ റദ്ദാക്കി. കവർ: ₹{covered}.",
        "rule_fixed_cost_exempt": "ഫിക്സ്ഡ്-MRP ഇംപ്ലാന്റിന് ആനുപാതിക കിഴിവില്ല ({clause}). കവർ: ₹{covered}.",
        "rule_disease_sublimit": "രോഗം തിരിച്ചുള്ള സബ്-ലിമിറ്റ് ബാധകമാണ് ({clause}). കവർ: ₹{covered}, കിഴിവ്: ₹{cut}.",
        "rule_waiting_period_active": "കാത്തിരിപ്പ് കാലാവധി പൂർത്തിയായിട്ടില്ല ({clause}). കിഴിവ്: ₹{cut}.",
        "rule_ped_waiting_period": "മുൻകാല രോഗങ്ങളുടെ കാത്തിരിപ്പ് കാലാവധി പൂർത്തിയായിട്ടില്ല ({clause}). കിഴിവ്: ₹{cut}.",
        "rule_package_rate_cap": "പാക്കേജ് നിരക്ക് പരിധി ബാധകമാണ് ({clause}). കവർ: ₹{covered}, കിഴിവ്: ₹{cut}.",
        "rule_standard_covered": "{clause} പ്രകാരം കവർ ലഭിക്കാൻ സാധ്യതയുണ്ട്.",
        "rule_fallback_needs_checking": "സ്വയമേവ സ്ഥിരീകരിക്കാനാവില്ല — ഇൻഷുറർ / TPA-യുമായി പരിശോധിക്കുക. തുക: ₹{needs}.",
    },
}


def normalize_lang(lang: str | None) -> str:
    code = (lang or "en").strip().lower()
    return code if code in _PACKS else "en"


def localize_evaluation(evaluation: dict[str, Any], lang: str | None = "en") -> dict[str, Any]:
    """Return a copy of `evaluation` with localized labels/reasons for `lang`."""
    code = normalize_lang(lang)
    pack = _PACKS[code]
    localized = deepcopy(evaluation)
    localized["language"] = code
    localized["disclaimer"] = pack["disclaimer"]
    localized["labels"] = {
        "total_billed": pack["summary_total_billed"],
        "total_likely_covered": pack["summary_likely_covered"],
        "total_likely_cut": pack["summary_likely_cut"],
        "total_needs_checking": pack["summary_needs_checking"],
    }

    if code == "en":
        for v in localized.get("verdicts", []):
            v["status_label"] = pack.get(v["status"], v["status"])
        return localized

    for v in localized.get("verdicts", []):
        v["status_label"] = pack.get(v["status"], v["status"])
        rule = v.get("rule_applied", "")
        clause = v["citations"][0]["clause_code"] if v.get("citations") else "N/A"
        tpl_key = f"rule_{rule}"
        if tpl_key in pack:
            v["reason_plain"] = pack[tpl_key].format(
                clause=clause,
                covered=v.get("covered_amount", "0"),
                cut=v.get("cut_amount", "0"),
                needs=v.get("needs_checking_amount", "0"),
            )
        elif v.get("status") == "needs_checking":
            v["reason_plain"] = pack["rule_fallback_needs_checking"].format(
                needs=v.get("needs_checking_amount", "0")
            )
    return localized
