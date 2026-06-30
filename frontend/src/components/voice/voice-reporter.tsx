"use client";

import { useEffect, useEffectEvent, useRef, useState } from "react";

import { useLanguage } from "@/lib/language-context";

interface VoiceReporterProps {
  onTranscript: (transcript: string) => void;
}

function getSpeechRecognitionConstructor() {
  if (typeof window === "undefined") {
    return null;
  }
  return (
    (window as Window & { SpeechRecognition?: any; webkitSpeechRecognition?: any }).SpeechRecognition ??
    (window as Window & { SpeechRecognition?: any; webkitSpeechRecognition?: any }).webkitSpeechRecognition ??
    null
  );
}

export function VoiceReporter({ onTranscript }: VoiceReporterProps) {
  const { language, t } = useLanguage();
  const [active, setActive] = useState(false);
  const [supported] = useState(() => Boolean(getSpeechRecognitionConstructor()));
  const [transcript, setTranscript] = useState("");
  const recognitionRef = useRef<any>(null);
  const handleTranscript = useEffectEvent((nextTranscript: string) => {
    setTranscript(nextTranscript);
    onTranscript(nextTranscript);
  });

  useEffect(() => {
    const SpeechRecognition = getSpeechRecognitionConstructor();
    if (!SpeechRecognition) {
      recognitionRef.current = null;
      return;
    }
    const recognition = new SpeechRecognition();
    recognition.lang = language === "hi" ? "hi-IN" : "en-IN";
    recognition.interimResults = true;
    recognition.continuous = true;
    recognition.onresult = (event: any) => {
      const nextTranscript = Array.from(event.results)
        .map((result: any) => result[0]?.transcript ?? "")
        .join(" ")
        .trim();
      handleTranscript(nextTranscript);
    };
    recognition.onend = () => setActive(false);
    recognitionRef.current = recognition;
    return () => {
      recognition.stop();
      if (recognitionRef.current === recognition) {
        recognitionRef.current = null;
      }
    };
  }, [language]);

  function toggle() {
    const recognition = recognitionRef.current;
    if (!recognition) {
      return;
    }
    if (active) {
      recognition.stop();
      setActive(false);
      return;
    }
    recognition.start();
    setActive(true);
  }

  return (
    <div className="rounded-3xl border border-civic-teal/15 bg-civic-mist/50 p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-civic-ink">{t("voiceTitle")}</h3>
          <p className="text-sm text-civic-slate">
            {t("voiceHelp")}
          </p>
        </div>
        <button
          type="button"
          disabled={!supported}
          onClick={toggle}
          className="rounded-full bg-civic-ink px-4 py-2 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          {active ? t("stopVoice") : t("startVoice")}
        </button>
      </div>
      <div className="mt-4 min-h-24 rounded-3xl bg-white/80 p-4 text-sm text-civic-slate">
        {supported ? transcript || t("voicePrompt") : t("voiceUnsupported")}
      </div>
    </div>
  );
}
