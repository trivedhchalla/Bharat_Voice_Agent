"use client";

import { useState, useRef, useEffect } from "react";
import { Mic, Square, Loader2, Volume2, Globe, Sparkles, Download, CheckCircle, FileText, User, RefreshCw, Play } from "lucide-react";
import { useChatStore } from "@/store/chatStore";
import axios from "axios";

const LANGUAGES = [
  { code: "hi-IN", name: "Hindi (हिन्दी)" },
  { code: "te-IN", name: "Telugu (తెలుగు)" },
  { code: "ta-IN", name: "Tamil (தமிழ்)" },
  { code: "kn-IN", name: "Kannada (ಕನ್ನಡ)" },
  { code: "ml-IN", name: "Malayalam (മലയാളം)" },
  { code: "mr-IN", name: "Marathi (मराठी)" },
  { code: "gu-IN", name: "Gujarati (ગુજરાતી)" },
  { code: "bn-IN", name: "Bengali (বাংলা)" },
  { code: "en-IN", name: "English" }
];

interface Scheme {
  id: string;
  title: string;
  description: string;
  benefits: string;
  source_url?: string;
  required_documents?: string[];
  eligibility_reason?: string;
}

export default function VoiceInterface() {
  const { messages, addMessage, clearMessages, isRecording, isProcessing, setRecording, setProcessing } = useChatStore();
  const [mediaRecorder, setMediaRecorder] = useState<MediaRecorder | null>(null);
  const [selectedLanguage, setSelectedLanguage] = useState("hi-IN");
  const [userId, setUserId] = useState<string>("");
  const [userProfile, setUserProfile] = useState<any>(null);
  const [schemes, setSchemes] = useState<Scheme[]>([]);
  const [draftedSchemes, setDraftedSchemes] = useState<Record<string, boolean>>({});
  const [draftingSchemeId, setDraftingSchemeId] = useState<string | null>(null);
  const [showProfile, setShowProfile] = useState(false);
  const [missingFields, setMissingFields] = useState<string[]>([]);
  const audioChunks = useRef<BlobPart[]>([]);
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);

  // Initialize unique user ID
  useEffect(() => {
    const newId = "user_" + Math.random().toString(36).substring(2, 11);
    setUserId(newId);
  }, []);

  const handleResetSession = () => {
    const newId = "user_" + Math.random().toString(36).substring(2, 11);
    setUserId(newId);
    clearMessages();
    setSchemes([]);
    setUserProfile(null);
    setDraftedSchemes({});
    setDraftingSchemeId(null);
    setMissingFields([]);
  };

  const playAudioBase64 = (base64Data: string) => {
    try {
      if (!base64Data) return;
      const audioUrl = `data:audio/wav;base64,${base64Data}`;
      if (audioPlayerRef.current) {
        audioPlayerRef.current.src = audioUrl;
        audioPlayerRef.current.play().catch(e => console.error("Playback failed", e));
      } else {
        const audio = new Audio(audioUrl);
        audioPlayerRef.current = audio;
        audio.play().catch(e => console.error("Playback failed", e));
      }
    } catch (err) {
      console.error("Audio playback error:", err);
    }
  };

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      audioChunks.current = [];
      
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunks.current.push(e.data);
      };

      recorder.onstop = async () => {
        const audioBlob = new Blob(audioChunks.current, { type: 'audio/webm' });
        audioChunks.current = [];
        await handleAudioSubmission(audioBlob);
      };

      setMediaRecorder(recorder);
      recorder.start();
      setRecording(true);
    } catch (err) {
      console.error("Error accessing mic:", err);
      alert("Microphone access is required to use Saarthi.");
    }
  };

  const stopRecording = () => {
    if (mediaRecorder) {
      mediaRecorder.stop();
      mediaRecorder.stream.getTracks().forEach(track => track.stop());
      setRecording(false);
    }
  };

  const handleAudioSubmission = async (audioBlob: Blob) => {
    setProcessing(true);
    try {
      const formData = new FormData();
      formData.append("audio", audioBlob, "recording.webm");
      formData.append("language_code", selectedLanguage);

      // 1. Voice transcription (STT)
      const sttResponse = await axios.post("http://localhost:8000/api/v1/stt", formData, {
        headers: { "Content-Type": "multipart/form-data" }
      });

      const transcript = sttResponse.data.transcript;
      if (!transcript) {
        addMessage({
          id: (Date.now() + 1).toString(),
          role: "agent",
          text: "I couldn't hear that clearly. Could you please repeat?"
        });
        setProcessing(false);
        return;
      }

      // Add user transcript message to the chat so it is visible immediately
      addMessage({ 
        id: Date.now().toString() + "_tr", 
        role: "user", 
        text: transcript 
      });

      // 2. Chat agent reasoning & TTS
      const chatResponse = await axios.post("http://localhost:8000/api/v1/chat", {
        message: transcript,
        session_id: userId,
        language: selectedLanguage
      });

      const { reply, audio_base64, profile, missing_fields } = chatResponse.data;
      
      addMessage({
        id: (Date.now() + 2).toString(),
        role: "agent",
        text: reply,
        audioUrl: audio_base64
      });

      if (audio_base64) {
        playAudioBase64(audio_base64);
      }

      if (profile) {
        setUserProfile(profile);
        setShowProfile(true);
      }

      // Update missing fields from backend
      const currentMissing = missing_fields || [];
      setMissingFields(currentMissing);

      // 3. Only fetch schemes if profile is complete
      if (currentMissing.length === 0) {
        const discoverResponse = await axios.get(`http://localhost:8000/api/v1/schemes/discover`, {
          params: { user_id: userId, language_code: selectedLanguage }
        });
        if (discoverResponse.data.schemes) {
          setSchemes(discoverResponse.data.schemes);
        }
      }

    } catch (error) {
      console.error("Submission error:", error);
      addMessage({
        id: (Date.now() + 1).toString(),
        role: "agent",
        text: "Sorry, there was an error processing your voice. Please ensure the backend server is running."
      });
    } finally {
      setProcessing(false);
    }
  };

  const handleDraftApplication = async (scheme: Scheme) => {
    setDraftingSchemeId(scheme.id);
    try {
      // Synchronously submit/draft application to launch Selenium & fill details
      await axios.post(`http://localhost:8000/api/v1/schemes/submit`, null, {
        params: { scheme_id: scheme.id, user_id: userId }
      });

      alert("Application Drafted");
      setDraftedSchemes(prev => ({ ...prev, [scheme.id]: true }));
    } catch (err) {
      console.error("Drafting error:", err);
      alert("Drafting failed. Make sure Chrome browser can open and target portal is reachable.");
    } finally {
      setDraftingSchemeId(null);
    }
  };

  const handleDownloadPDF = (schemeId: string) => {
    const downloadUrl = `http://localhost:8000/api/v1/schemes/pdf-draft?scheme_id=${schemeId}&user_id=${userId}`;
    window.open(downloadUrl, "_blank");
  };

  return (
    <div className="flex flex-col h-full max-w-4xl w-full mx-auto bg-slate-900 border border-slate-800 rounded-3xl overflow-hidden shadow-2xl backdrop-blur-md">
      {/* Hidden audio element for browser interaction compatibility */}
      <audio ref={audioPlayerRef} className="hidden" />

      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800 bg-slate-950/60">
        <div className="flex items-center space-x-2">
          <Sparkles className="w-6 h-6 text-indigo-400 animate-pulse" />
          <span className="font-bold text-lg text-white">Saarthi Voice Assistant</span>
        </div>
        <div className="flex items-center space-x-3">
          <button 
            onClick={handleResetSession}
            title="Reset Session"
            className="p-2 hover:bg-slate-800 text-slate-400 hover:text-white rounded-full transition-colors"
          >
            <RefreshCw className="w-5 h-5" />
          </button>
          {userProfile && (
            <button 
              onClick={() => setShowProfile(!showProfile)}
              className="flex items-center space-x-1.5 px-3 py-1.5 bg-slate-800 text-slate-200 hover:bg-indigo-600 hover:text-white rounded-lg text-xs font-semibold transition-all"
            >
              <User className="w-4 h-4" />
              <span>{showProfile ? "Hide Profile" : "Show Profile"}</span>
            </button>
          )}
        </div>
      </div>

      {/* Chat logs container */}
      <div className="flex-1 overflow-y-auto px-6 py-4 space-y-4 min-h-[350px] max-h-[450px] bg-slate-900/40">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-slate-500 py-12 space-y-3">
            <Mic className="w-12 h-12 text-slate-700 animate-bounce" />
            <p className="text-center text-sm font-medium">Select your language below, press the microphone button, and start speaking!</p>
          </div>
        ) : (
          messages.map((msg) => (
            <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'} items-end space-x-2`}>
              {msg.role === 'agent' && msg.audioUrl && (
                <button
                  onClick={() => playAudioBase64(msg.audioUrl!)}
                  className="p-2 bg-slate-800 hover:bg-indigo-600 text-slate-400 hover:text-white rounded-full transition-all border border-slate-800 mb-1"
                  title="Play audio response"
                >
                  <Volume2 className="w-4 h-4" />
                </button>
              )}
              <div className={`p-4 rounded-2xl max-w-[85%] whitespace-pre-wrap break-words transition-all shadow-sm ${msg.role === 'user' ? 'bg-indigo-600 text-white rounded-br-none' : 'bg-slate-800 border border-slate-700 text-slate-100 rounded-bl-none'}`}>
                {msg.text}
              </div>
            </div>
          ))
        )}
        {isProcessing && (
          <div className="flex justify-start">
            <div className="p-4 rounded-2xl bg-slate-800/80 border border-slate-700 flex items-center space-x-2">
              <Loader2 className="w-5 h-5 animate-spin text-indigo-400" />
              <span className="text-sm text-slate-400 font-medium">Processing Audio...</span>
            </div>
          </div>
        )}
      </div>

      {/* Profile display section inside same panel (Collapsible) */}
      {showProfile && userProfile && (() => {
        const REQUIRED = ["state", "annual_income", "occupation", "caste_category"];
        const SKIP_KEYS = ["id", "updated_at", "created_at", "session_id"];
        const totalRequired = REQUIRED.length;
        const filledRequired = REQUIRED.filter(f => {
          const v = userProfile[f];
          return v !== null && v !== undefined && v !== "" && v !== "Not Specified";
        }).length;
        const progressPct = Math.round((filledRequired / totalRequired) * 100);

        // Only show cards that have real values OR are required-missing
        const visibleEntries = Object.entries(userProfile).filter(([key, val]) => {
          if (SKIP_KEYS.includes(key)) return false;
          const hasValue = val !== null && val !== undefined && val !== "" && val !== "Not Specified";
          const isRequired = REQUIRED.includes(key);
          return hasValue || isRequired;
        });

        return (
          <div className="px-6 py-4 border-t border-slate-800 bg-slate-950/40 text-slate-300">
            {/* Header + progress */}
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-bold text-slate-100 flex items-center space-x-2">
                <User className="w-4 h-4 text-indigo-400" />
                <span>Profile</span>
              </h3>
              <div className="flex items-center space-x-2">
                <span className="text-[11px] text-slate-400 font-medium">{filledRequired}/{totalRequired} required</span>
                <div className="w-24 h-1.5 bg-slate-800 rounded-full overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all duration-700"
                    style={{
                      width: `${progressPct}%`,
                      background: progressPct === 100 ? '#22c55e' : '#f59e0b'
                    }}
                  />
                </div>
              </div>
            </div>

            {/* Missing fields banner — shown until all required filled */}
            {missingFields.length > 0 && (
              <div className="mb-3 flex items-center space-x-2 bg-amber-500/10 border border-amber-500/30 rounded-xl px-3 py-2">
                <span className="text-amber-400 text-sm">⚠️</span>
                <div className="flex flex-wrap gap-1.5 items-center">
                  <span className="text-[11px] font-bold text-amber-400 mr-1">Need:</span>
                  {missingFields.map(f => (
                    <span key={f} className="bg-amber-500/20 text-amber-300 text-[10px] font-semibold px-2 py-0.5 rounded-full border border-amber-500/30 capitalize animate-pulse">
                      {f.replace(/_/g, " ")}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* All green when complete */}
            {missingFields.length === 0 && schemes.length > 0 && (
              <div className="mb-3 flex items-center space-x-2 bg-emerald-500/10 border border-emerald-500/30 rounded-xl px-3 py-2">
                <CheckCircle className="w-4 h-4 text-emerald-400 flex-shrink-0" />
                <span className="text-[11px] font-semibold text-emerald-400">Profile complete! Eligible schemes discovered below.</span>
              </div>
            )}

            {/* Dynamic cards — only fields with values + required fields */}
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
              {visibleEntries.map(([key, val]) => {
                const isMissing = missingFields.includes(key);
                const hasValue = val !== null && val !== undefined && val !== "" && val !== "Not Specified";
                return (
                  <div
                    key={key}
                    className={`border p-2.5 rounded-xl transition-all duration-500 ${
                      isMissing
                        ? "border-amber-500/40 bg-amber-500/5"
                        : "border-indigo-500/30 bg-indigo-500/5"
                    }`}
                    style={{ animation: hasValue ? 'fadeInUp 0.4s ease' : undefined }}
                  >
                    <span className={`block text-[10px] font-bold uppercase tracking-wider mb-0.5 ${
                      isMissing ? "text-amber-500" : "text-indigo-400"
                    }`}>
                      {key.replace(/_/g, " ")}
                    </span>
                    <span className={`text-xs font-semibold ${
                      isMissing ? "text-amber-400 italic" : "text-slate-100"
                    }`}>
                      {hasValue ? String(val) : "—"}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        );
      })()}

      {/* Eligible schemes listing section inside same panel */}
      {schemes.length > 0 && (
        <div className="px-6 py-4 border-t border-slate-800 bg-slate-950/20 max-h-[300px] overflow-y-auto">
          <h3 className="text-sm font-bold text-slate-100 mb-3 flex items-center space-x-2">
            <Sparkles className="w-4 h-4 text-indigo-400" />
            <span>Eligible Schemes Discovered</span>
          </h3>
          <div className="space-y-4">
            {schemes.map((scheme) => (
              <div key={scheme.id} className="bg-slate-900 border border-slate-800 p-4 rounded-2xl flex flex-col justify-between">
                <div>
                  <h4 className="font-bold text-indigo-400 text-sm mb-1.5">{scheme.title}</h4>
                  <p className="text-xs text-slate-300 mb-3 leading-relaxed">{scheme.description}</p>
                  
                  {scheme.benefits && (
                    <div className="text-[11px] text-slate-400 mb-2">
                      <strong className="text-slate-300">Benefits:</strong> {scheme.benefits}
                    </div>
                  )}

                  {scheme.required_documents && scheme.required_documents.length > 0 && (
                    <div className="mb-3">
                      <span className="text-[10px] text-slate-400 block font-bold uppercase tracking-wider">Required Documents:</span>
                      <div className="flex flex-wrap gap-1 mt-1">
                        {scheme.required_documents.map((doc, docIdx) => (
                          <span key={docIdx} className="bg-slate-800 text-[10px] text-slate-300 px-2 py-0.5 rounded border border-slate-800">
                            {doc}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>

                <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2.5 pt-3 border-t border-slate-800/60 mt-2">
                  <button
                    onClick={() => handleDraftApplication(scheme)}
                    disabled={draftingSchemeId !== null}
                    className="flex-1 flex items-center justify-center space-x-1.5 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 disabled:bg-slate-800 text-white rounded-xl text-xs font-semibold shadow-md transition-colors"
                  >
                    {draftingSchemeId === scheme.id ? (
                      <>
                        <Loader2 className="w-4 h-4 animate-spin text-white" />
                        <span>Opening Portal...</span>
                      </>
                    ) : draftedSchemes[scheme.id] ? (
                      <>
                        <CheckCircle className="w-4 h-4 text-emerald-400" />
                        <span>Drafted in Portal</span>
                      </>
                    ) : (
                      <>
                        <FileText className="w-4 h-4" />
                        <span>Draft Application in Portal</span>
                      </>
                    )}
                  </button>

                  <button
                    onClick={() => handleDownloadPDF(scheme.id)}
                    disabled={!draftedSchemes[scheme.id]}
                    className={`flex items-center justify-center space-x-1.5 px-4 py-2 rounded-xl text-xs font-semibold border transition-all ${
                      draftedSchemes[scheme.id] 
                        ? 'border-indigo-500 bg-indigo-500/10 text-indigo-400 hover:bg-indigo-600 hover:text-white cursor-pointer' 
                        : 'border-slate-800 bg-slate-900 text-slate-600 cursor-not-allowed'
                    }`}
                  >
                    <Download className="w-4 h-4" />
                    <span>Download PDF Draft</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Input / Control Bar */}
      <div className="flex flex-col items-center space-y-4 px-6 py-5 border-t border-slate-800 bg-slate-950/60">
        <div className="flex items-center space-x-2 bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-full shadow-sm">
          <Globe className="w-4 h-4 text-slate-500" />
          <select 
            value={selectedLanguage} 
            onChange={(e) => setSelectedLanguage(e.target.value)}
            disabled={isRecording || isProcessing}
            className="bg-transparent text-sm text-slate-300 focus:outline-none cursor-pointer font-medium"
          >
            {LANGUAGES.map((lang) => (
              <option key={lang.code} value={lang.code} className="bg-slate-900 text-white">
                {lang.name}
              </option>
            ))}
          </select>
        </div>

        <div className="flex justify-center items-center">
          {!isRecording ? (
            <button 
              onClick={startRecording}
              disabled={isProcessing}
              className="flex items-center justify-center w-16 h-16 bg-indigo-600 hover:bg-indigo-500 disabled:bg-slate-800 text-white rounded-full shadow-lg transition-transform hover:scale-105 active:scale-95"
            >
              <Mic className="w-7 h-7" />
            </button>
          ) : (
            <button 
              onClick={stopRecording}
              className="flex items-center justify-center w-16 h-16 bg-red-600 hover:bg-red-500 text-white rounded-full shadow-lg transition-transform hover:scale-105 active:scale-95 animate-pulse"
            >
              <Square className="w-5 h-5 fill-current" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
