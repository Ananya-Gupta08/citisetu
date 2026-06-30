"use client";

import { createContext, useContext, useState } from "react";

import type { LanguageCode } from "@/lib/types";

const STORAGE_KEY = "citysetu-language";

type DictionaryValue = Record<string, string>;

const translations: Record<LanguageCode, DictionaryValue> = {
  en: {
    language: "Language",
    reportIssue: "Report Issue",
    dashboard: "Dashboard",
    notifications: "Notifications",
    profile: "Profile",
    voiceTitle: "Voice reporting",
    voiceHelp: "English and Hindi dictation feed directly into the report description.",
    startVoice: "Start voice reporting",
    stopVoice: "Stop voice reporting",
    voicePrompt: "Tap the microphone and describe the issue around you.",
    voiceUnsupported: "Speech recognition is not supported in this browser.",
    analyzing: "Analyzing media with Gemini",
    supportExisting: "Support Existing Issue",
    addMorePhotos: "Add More Photos",
    addCameraAngle: "Add Another Camera Angle",
    addAdditionalEvidence: "Add Additional Evidence",
    createSeparateReport: "Create Separate Report",
  },
  hi: {
    language: "भाषा",
    reportIssue: "समस्या दर्ज करें",
    dashboard: "डैशबोर्ड",
    notifications: "सूचनाएं",
    profile: "प्रोफाइल",
    voiceTitle: "आवाज से रिपोर्टिंग",
    voiceHelp: "अंग्रेज़ी और हिंदी बोलकर दर्ज किया गया विवरण सीधे रिपोर्ट में जुड़ता है।",
    startVoice: "आवाज से रिपोर्ट शुरू करें",
    stopVoice: "आवाज से रिपोर्ट बंद करें",
    voicePrompt: "माइक्रोफोन चालू करें और आसपास की समस्या बताएं।",
    voiceUnsupported: "इस ब्राउज़र में स्पीच रिकग्निशन उपलब्ध नहीं है।",
    analyzing: "Gemini मीडिया का विश्लेषण कर रहा है",
    supportExisting: "मौजूदा शिकायत को समर्थन दें",
    addMorePhotos: "और फोटो जोड़ें",
    addCameraAngle: "दूसरा कैमरा एंगल जोड़ें",
    addAdditionalEvidence: "अतिरिक्त प्रमाण जोड़ें",
    createSeparateReport: "अलग शिकायत बनाएं",
  },
};

interface LanguageContextValue {
  language: LanguageCode;
  setLanguage: (language: LanguageCode) => void;
  t: (key: keyof typeof translations.en) => string;
}

const LanguageContext = createContext<LanguageContextValue | null>(null);

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [language, setLanguageState] = useState<LanguageCode>(() => {
    if (typeof window === "undefined") {
      return "en";
    }
    const saved = window.localStorage.getItem(STORAGE_KEY);
    return saved === "hi" || saved === "en" ? saved : "en";
  });

  function setLanguage(next: LanguageCode) {
    setLanguageState(next);
    if (typeof window !== "undefined") {
      window.localStorage.setItem(STORAGE_KEY, next);
    }
  }

  function t(key: keyof typeof translations.en) {
    return translations[language][key] ?? translations.en[key];
  }

  return <LanguageContext.Provider value={{ language, setLanguage, t }}>{children}</LanguageContext.Provider>;
}

export function useLanguage() {
  const context = useContext(LanguageContext);
  if (!context) {
    throw new Error("useLanguage must be used within LanguageProvider");
  }
  return context;
}
