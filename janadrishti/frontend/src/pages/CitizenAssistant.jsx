import React, { useState, useEffect, useContext, useRef, useCallback } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import { getLanguageMeta } from '../i18n/languages';
import apiClient, { API_BASE_URL } from '../api/client';
import MarkdownMessage from '../components/MarkdownMessage';
import { executeAssistantAction, isSafeExternalUrl } from '../utils/actionExecutor';
import {
  VOICE_LOCALE_MAP,
  detectScriptLang,
  findMatchingVoice,
  getVoicePrivacyNotice,
  isSpeechRecognitionSupported,
  isSpeechSynthesisSupported,
} from '../utils/voiceService';
import {
  Send, Mic, MicOff, FileText, HelpCircle, Download, Save, Copy,
  RotateCcw, Clock, Landmark, Plus, Trash2, Edit3, Check, X,
  ExternalLink, Volume2, VolumeX, Square, Globe, ShieldCheck,
  History, MessageSquare, Sparkles, AlertTriangle
} from 'lucide-react';

const WELCOME_MESSAGE = {
  id: 'welcome',
  role: 'assistant',
  contentEn:
    'Hello! I am **Janadrishti AI (ಜನದೃಷ್ಟಿ)**.\n\nYou can ask me:\n- **Government procedures & Sakala deadlines** (*"How do I apply for an income certificate?"*)\n- **Verified portal navigation** (*"Open Seva Sindhu"*, *"Open DigiLocker"*, *"Take me to my grievance history"*)\n- **Grievance & RTI drafting** under Sakala Act 2011 / RTI Act 2005\n- **General knowledge, education, career, or technology questions** in English, Kannada, or Kanglish.',
  contentKn:
    'ನಮಸ್ಕಾರ! ನಾನು **ಜನದೃಷ್ಟಿ ಎಐ (Janadrishti AI)**.\n\nನೀವು ನನ್ನನ್ನು ಇವುಗಳನ್ನು ಕೇಳಬಹುದು:\n- **ಸರ್ಕಾರಿ ಸೇವೆಗಳ ವಿಧಾನ ಮತ್ತು ಸಕಾಲ ಗಡುವು** (*"ಆದಾಯ ಪ್ರಮಾಣಪತ್ರಕ್ಕೆ ಹೇಗೆ ಅರ್ಜಿ ಸಲ್ಲಿಸಬೇಕು?"*)\n- **ಅಧಿಕೃತ ಪೋರ್ಟಲ್ ನ್ಯಾವಿಗೇಷನ್** (*"ಸೇವಾ ಸಿಂಧು ವೆಬ್‌ಸೈಟ್ ತೆರೆಯಿರಿ"*, *"Sakala website open madi"*)\n- **ದೂರು ಮತ್ತು ಆರ್‌ಟಿಐ ಅರ್ಜಿ ರಚನೆ**\n- **ಸಾಮಾನ್ಯ ಜ್ಞಾನ, ಶಿಕ್ಷಣ ಮತ್ತು ತಂತ್ರಜ್ಞಾನ ಪ್ರಶ್ನೆಗಳು**.',
  sources: [],
  actions: [],
  matched_websites: [],
  suggested_followups: [
    'How do I apply for an income certificate?',
    'Open Seva Sindhu',
    'Open my Janadrishti dashboard',
    'Take me to my grievance history'
  ]
};

const CitizenAssistant = ({ section = 'assistant' }) => {
  const { t, ti, lang, effectiveVoiceInLang, enabledLanguages } = useContext(ThemeContext);
  const navigate = useNavigate();
  const location = useLocation();
  const messagesEndRef = useRef(null);
  const abortControllerRef = useRef(null);

  const [aiResponseLang, setAiResponseLang] = useState('auto');

  // Conversation sidebar & chat states
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [editingConvId, setEditingConvId] = useState(null);
  const [editingTitle, setEditingTitle] = useState('');
  const [showSidebar, setShowSidebar] = useState(false);

  const [query, setQuery] = useState('');
  const [messages, setMessages] = useState([WELCOME_MESSAGE]);
  const [streamingText, setStreamingText] = useState('');
  const [isGenerating, setIsGenerating] = useState(false);
  const [useWebSearch, setUseWebSearch] = useState(true);
  const [listening, setListening] = useState(false);
  const [voicePrivacyNoticeOpen, setVoicePrivacyNoticeOpen] = useState(false);
  const [voicePrivacyAccepted, setVoicePrivacyAccepted] = useState(false);
  const [voiceDraftTranscript, setVoiceDraftTranscript] = useState('');
  const [voiceInputLang, setVoiceInputLang] = useState(() => effectiveVoiceInLang || lang || 'kn');
  const [voiceError, setVoiceError] = useState('');
  const [voiceTranscribing, setVoiceTranscribing] = useState(false);
  const [ttsRate, setTtsRate] = useState(1.0);
  const [ttsPaused, setTtsPaused] = useState(false);
  const recognitionRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const mediaStreamRef = useRef(null);
  const audioChunksRef = useRef([]);
  const [speakingMsgId, setSpeakingMsgId] = useState(null);

  useEffect(() => {
    setVoiceInputLang(effectiveVoiceInLang || lang || 'kn');
  }, [effectiveVoiceInLang, lang]);

  useEffect(() => {
    if (isSpeechSynthesisSupported()) {
      window.speechSynthesis.getVoices();
    }
    return () => {
      try {
        recognitionRef.current?.abort();
      } catch {
        // ignore cleanup abort errors
      }
      window.speechSynthesis?.cancel();
    };
  }, []);
  const [chatError, setChatError] = useState('');
  const [popupFallbackUrl, setPopupFallbackUrl] = useState('');

  // Right panel tabs: 'builder' | 'history' | 'portals'
  const [rightTab, setRightTab] = useState('builder');
  const [analysis, setAnalysis] = useState(null);

  // Citizen details & draft composer
  const [citizenName, setCitizenName] = useState(localStorage.getItem('userName') || '');
  const [citizenPhone, setCitizenPhone] = useState('');
  const [citizenAddress, setCitizenAddress] = useState('');
  const [acknowledgmentNumber, setAcknowledgmentNumber] = useState('');
  const [consentAnonymized, setConsentAnonymized] = useState(false);

  const [generatedLetter, setGeneratedLetter] = useState('');
  const [actionType, setActionType] = useState('IPGRS');
  const [draftGenerating, setDraftGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [notification, setNotification] = useState('');

  // History & portals
  const [grievanceHistory, setGrievanceHistory] = useState([]);
  const [rtiHistory, setRtiHistory] = useState([]);
  const [portalList, setPortalList] = useState([]);
  const [portalSearch, setPortalSearch] = useState('');

  const showToast = useCallback((msg) => {
    setNotification(msg);
    setTimeout(() => setNotification(''), 3500);
  }, []);

  // Sync URL ?tab=history or route section prop
  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const tabParam = params.get('tab');
    if (tabParam === 'history' || tabParam === 'portals' || tabParam === 'builder') {
      setRightTab(tabParam);
      return;
    }
    if (section === 'services') {
      setRightTab('portals');
    } else if (section === 'grievances' || section === 'tracking') {
      setRightTab('history');
    } else if (section === 'history') {
      setShowSidebar(true);
      setRightTab('history');
    } else if (section === 'rti-generator') {
      setRightTab('builder');
      setActionType('RTI');
    } else if (section === 'complaint-generator') {
      setRightTab('builder');
      setActionType('SAKALA_APPEAL');
    } else if (section === 'sakala-checker') {
      setRightTab('builder');
    } else {
      setRightTab('builder');
    }
  }, [location.search, section]);

  const fetchHistory = useCallback(async () => {
    const token = localStorage.getItem('token');
    if (!token) return;
    try {
      const [gRes, rRes] = await Promise.all([
        apiClient.get('/api/grievances'),
        apiClient.get('/api/rti'),
      ]);
      setGrievanceHistory(gRes.data || []);
      setRtiHistory(rRes.data || []);
    } catch (err) {
      console.error('Failed to load history:', err);
    }
  }, []);

  const fetchConversations = useCallback(async () => {
    const token = localStorage.getItem('token');
    if (!token) return;
    try {
      const res = await apiClient.get('/api/assistant/conversations');
      setConversations(res.data || []);
    } catch (err) {
      console.error('Failed to load conversations:', err);
    }
  }, []);

  const fetchPortals = useCallback(async () => {
    try {
      const res = await apiClient.get('/api/websites?official_only=true');
      setPortalList(res.data || []);
    } catch (err) {
      console.error('Failed to fetch portal directory:', err);
    }
  }, []);

  useEffect(() => {
    fetchHistory();
    fetchConversations();
    fetchPortals();
  }, [fetchHistory, fetchConversations, fetchPortals]);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const convParam = params.get('conv');
    if (convParam) {
      loadConversation(Number(convParam));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.search]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streamingText]);

  const loadConversation = async (convId) => {
    try {
      const res = await apiClient.get(`/api/assistant/conversations/${convId}`);
      const detail = res.data;
      setActiveConversationId(detail.conversation_id);
      if (detail.messages && detail.messages.length > 0) {
        setMessages(
          detail.messages.map((m) => ({
            id: `msg-${m.message_id}`,
            role: m.role,
            content: m.content,
            intent: m.intent,
            language: m.language,
            sources: m.sources || [],
            actions: m.actions || [],
            suggested_followups: m.suggested_followups || [],
          }))
        );
      } else {
        setMessages([WELCOME_MESSAGE]);
      }
      setShowSidebar(false);
    } catch (err) {
      console.error(err);
      setChatError(t('Failed to load conversation.', 'ಸಂವಾದವನ್ನು ಲೋಡ್ ಮಾಡಲು ವಿಫಲವಾಗಿದೆ.'));
    }
  };

  const handleNewChat = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    setActiveConversationId(null);
    setMessages([WELCOME_MESSAGE]);
    setStreamingText('');
    setChatError('');
    setPopupFallbackUrl('');
    setShowSidebar(false);
  };

  const handleRenameConversation = async (convId) => {
    if (!editingTitle.trim()) {
      setEditingConvId(null);
      return;
    }
    try {
      await apiClient.patch(`/api/assistant/conversations/${convId}`, {
        title: editingTitle.trim(),
      });
      setEditingConvId(null);
      fetchConversations();
    } catch (err) {
      console.error(err);
      showToast(t('Could not rename conversation.', 'ಹೆಸರು ಬದಲಾಯಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ.'));
    }
  };

  const handleDeleteConversation = async (convId, e) => {
    e.stopPropagation();
    try {
      await apiClient.delete(`/api/assistant/conversations/${convId}`);
      if (activeConversationId === convId) {
        handleNewChat();
      }
      fetchConversations();
    } catch (err) {
      console.error(err);
      showToast(t('Could not delete conversation.', 'ಸಂವಾದವನ್ನು ಅಳಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ.'));
    }
  };

  // Voice Input (Browser Web Speech API with automatic transient MediaRecorder + Gemini audio fallback)
  const cleanupFallbackRecorder = () => {
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((tr) => tr.stop());
      mediaStreamRef.current = null;
    }
    mediaRecorderRef.current = null;
    audioChunksRef.current = [];
  };

  const stopOrCancelSpeechRecognition = (clearDraft = false) => {
    if (recognitionRef.current) {
      try {
        if (clearDraft) {
          recognitionRef.current.abort();
        } else {
          recognitionRef.current.stop();
        }
      } catch {
        // ignore stop/abort errors
      }
      recognitionRef.current = null;
    }
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      try {
        if (clearDraft) {
          audioChunksRef.current = [];
          mediaRecorderRef.current.ondataavailable = null;
          mediaRecorderRef.current.onstop = cleanupFallbackRecorder;
        }
        mediaRecorderRef.current.stop();
      } catch {
        cleanupFallbackRecorder();
      }
    }
    setListening(false);
    if (clearDraft) setVoiceDraftTranscript('');
  };

  const startFallbackMediaRecording = async () => {
    setVoiceError('');
    if (!navigator?.mediaDevices?.getUserMedia || typeof window.MediaRecorder === 'undefined') {
      const msg = t(
        'Microphone capture is unavailable in this browser. Please enable microphone access or type below.',
        'ಈ ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಮೈಕ್ರೊಫೋನ್ ಲಭ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ಕೆಳಗೆ ಟೈಪ್ ಮಾಡಿ.'
      );
      setVoiceError(msg);
      showToast(msg);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;
      audioChunksRef.current = [];
      const preferredMime = window.MediaRecorder.isTypeSupported('audio/webm')
        ? 'audio/webm'
        : window.MediaRecorder.isTypeSupported('audio/mp4')
          ? 'audio/mp4'
          : '';
      const recorder = preferredMime
        ? new window.MediaRecorder(stream, { mimeType: preferredMime })
        : new window.MediaRecorder(stream);
      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) {
          audioChunksRef.current.push(e.data);
        }
      };

      recorder.onstop = async () => {
        setListening(false);
        const chunks = audioChunksRef.current.slice();
        const mime = recorder.mimeType || preferredMime || 'audio/webm';
        cleanupFallbackRecorder();
        if (chunks.length === 0) return;

        setVoiceTranscribing(true);
        try {
          const blob = new Blob(chunks, { type: mime });
          const fd = new FormData();
          fd.append('audio', blob, mime.includes('mp4') ? 'voice.mp4' : 'voice.webm');
          fd.append('language', voiceInputLang || lang || 'en');
          const res = await apiClient.post('/api/assistant/transcribe', fd, {
            headers: { 'Content-Type': 'multipart/form-data' },
          });
          const transcript = (res.data?.transcript || '').trim();
          if (transcript) {
            setVoiceDraftTranscript(transcript);
          } else {
            setVoiceError('No clear speech detected in recording. Please speak closer to the mic and try again.');
          }
        } catch (err) {
          setVoiceError(err.response?.data?.detail || 'Could not transcribe voice snippet. Please type your query directly.');
        } finally {
          setVoiceTranscribing(false);
        }
      };

      recorder.start();
      setListening(true);
    } catch (err) {
      cleanupFallbackRecorder();
      setListening(false);
      const denied = err?.name === 'NotAllowedError' || err?.name === 'PermissionDeniedError';
      const msg = denied
        ? 'Microphone permission denied by browser or macOS. Allow Microphone access in browser site settings and macOS System Settings -> Privacy & Security -> Microphone.'
        : 'Could not access microphone device. Check your audio input settings or type your query.';
      setVoiceError(msg);
      showToast(msg);
    }
  };

  const beginSpeechRecording = () => {
    setVoiceError('');
    if (!isSpeechRecognitionSupported()) {
      startFallbackMediaRecording();
      return;
    }
    const targetLocale = VOICE_LOCALE_MAP[voiceInputLang] || 'en-IN';
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    let recognition;
    try {
      recognition = new SpeechRecognition();
    } catch {
      startFallbackMediaRecording();
      return;
    }
    recognition.lang = targetLocale;
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.maxAlternatives = 1;
    recognitionRef.current = recognition;

    let finalChunks = '';
    recognition.onstart = () => {
      setVoiceError('');
      setListening(true);
    };
    recognition.onresult = (event) => {
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const chunk = event.results[i][0]?.transcript || '';
        if (event.results[i].isFinal) {
          finalChunks += `${chunk} `;
        } else {
          interim += chunk;
        }
      }
      const combined = `${finalChunks}${interim}`.trim();
      if (combined) {
        setVoiceDraftTranscript(combined);
      }
      if (finalChunks.trim() && !interim) {
        setListening(false);
      }
    };
    recognition.onerror = (evt) => {
      setListening(false);
      recognitionRef.current = null;
      const errCode = evt?.error || 'unknown';
      // When browser built-in speech cloud/service is disabled or doesn't support this Indic language,
      // seamlessly switch to transient MediaRecorder + Gemini audio transcription instead of blocking!
      if (errCode === 'service-not-allowed' || errCode === 'language-not-supported' || errCode === 'network') {
        startFallbackMediaRecording();
        return;
      }
      const errMessages = {
        'not-allowed': 'Microphone permission denied. Allow microphone access in browser site settings and macOS Privacy & Security -> Microphone.',
        'audio-capture': 'No working microphone detected. Check your OS microphone device settings or type your query.',
        'no-speech': 'No speech was detected. Speak clearly closer to the microphone and try again.',
        aborted: '',
      };
      const friendly = errMessages[errCode] ?? `Voice input stopped (${errCode}). Please try again or type your query.`;
      if (friendly) {
        setVoiceError(friendly);
        showToast(friendly);
      }
    };
    recognition.onend = () => {
      setListening(false);
      recognitionRef.current = null;
    };

    try {
      recognition.start();
    } catch {
      recognitionRef.current = null;
      startFallbackMediaRecording();
    }
  };

  const startSpeechRecognition = () => {
    setVoiceError('');
    if (listening) {
      stopOrCancelSpeechRecognition(false);
      return;
    }
    if (!voicePrivacyAccepted) {
      setVoicePrivacyNoticeOpen(true);
      return;
    }
    beginSpeechRecording();
  };

  // Text-to-Speech (Read Aloud across all scripts with voice hydration & clear error reporting)
  const toggleSpeakMessage = (msgId, text) => {
    setVoiceError('');
    if (!isSpeechSynthesisSupported()) {
      const msg = t('Text-to-speech is not supported in this browser.', 'ಈ ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಓದುವ ಸೌಲಭ್ಯ ಲಭ್ಯವಿಲ್ಲ.');
      setVoiceError(msg);
      showToast(msg);
      return;
    }
    if (speakingMsgId === msgId) {
      window.speechSynthesis.cancel();
      setSpeakingMsgId(null);
      setTtsPaused(false);
      return;
    }
    window.speechSynthesis.cancel();
    setTtsPaused(false);
    const cleanText = (text || '').replace(/[#*`>[()\]]/g, ' ').slice(0, 1200);
    const fallbackCode = aiResponseLang === 'auto' ? lang : aiResponseLang;
    const detectedTarget = detectScriptLang(cleanText, fallbackCode);
    const { voice, availableVoices } = findMatchingVoice(detectedTarget);
    if (detectedTarget !== 'en' && availableVoices.length > 0 && !voice) {
      const msg = `No native ${detectedTarget.toUpperCase()} speech voice installed in this browser; playing via default OS speech engine or read the text directly.`;
      setVoiceError(msg);
      showToast(msg);
    }
    const utterance = new SpeechSynthesisUtterance(cleanText);
    const ttsMeta = getLanguageMeta(detectedTarget);
    utterance.lang = voice?.lang || ttsMeta.voiceLocale || 'en-IN';
    if (voice) utterance.voice = voice;
    utterance.rate = ttsRate;
    utterance.onend = () => {
      setSpeakingMsgId(null);
      setTtsPaused(false);
    };
    utterance.onerror = () => {
      setSpeakingMsgId(null);
      setTtsPaused(false);
    };
    setSpeakingMsgId(msgId);
    window.speechSynthesis.speak(utterance);
  };

  const togglePauseResumeTts = () => {
    if (!isSpeechSynthesisSupported() || !speakingMsgId) return;
    if (ttsPaused) {
      window.speechSynthesis.resume();
      setTtsPaused(false);
    } else {
      window.speechSynthesis.pause();
      setTtsPaused(true);
    }
  };

  const triggerLetterGeneration = useCallback(async (descText, svcId, action) => {
    setDraftGenerating(true);
    try {
      const res = await apiClient.post('/api/grievances/generate', {
        text: descText,
        service_id: svcId || null,
        language_preference: lang,
        action_type: action,
        citizen_details: {
          name: citizenName || 'Citizen Name',
          phone: citizenPhone || '9999999999',
          address: citizenAddress || 'Karnataka, India',
        },
      });
      setGeneratedLetter(res.data.generated_letter);
      setRightTab('builder');
    } catch (err) {
      console.error(err);
    } finally {
      setDraftGenerating(false);
    }
  }, [lang, citizenName, citizenPhone, citizenAddress]);

  const handleActionClick = useCallback(
    (action) => {
      const res = executeAssistantAction(action, navigate, {
        onOpenHistory: () => setRightTab('history'),
        onGenerateDraft: (type) => {
          setActionType(type);
          const lastUser = [...messages].reverse().find((m) => m.role === 'user');
          triggerLetterGeneration(lastUser?.content || 'Service delay assistance', analysis?.service_id, type);
        },
        onShowDocuments: (payload) => {
          if (payload?.documents) {
            showToast(
              `${payload.service_name || 'Documents'}: ${payload.documents.join(', ')}`
            );
          }
        },
        onCheckDeadline: (payload) => {
          if (payload?.sla_days) {
            showToast(
              `Sakala SLA for ${payload.service_name}: ${payload.sla_days} working days (${payload.designated_officer})`
            );
          }
        },
      });

      if (!res.ok) {
        setChatError(res.reason || 'Action blocked by safety policy.');
      } else if (res.popupBlocked) {
        setPopupFallbackUrl(res.url);
        showToast(t('Popup blocked by browser — click the highlighted portal button below.', 'ಬ್ರೌಸರ್ ಪಾಪ್-ಅಪ್ ತಡೆದಿದೆ — ಕೆಳಗಿನ ಪೋರ್ಟಲ್ ಬಟನ್ ಕ್ಲಿಕ್ ಮಾಡಿ.'));
      }
    },
    [navigate, messages, analysis, showToast, t, triggerLetterGeneration]
  );

  const handleStopGeneration = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setIsGenerating(false);
    if (streamingText.trim()) {
      setMessages((prev) => [
        ...prev,
        {
          id: `stopped-${Date.now()}`,
          role: 'assistant',
          content: streamingText + '\n\n*(Generation stopped)*',
          sources: [],
          actions: [],
          suggested_followups: [],
        },
      ]);
      setStreamingText('');
    }
  };

  const sendMessage = async (overrideText = null) => {
    const userText = (overrideText ?? query).trim();
    if (!userText || isGenerating) return;

    setChatError('');
    setPopupFallbackUrl('');
    if (overrideText === null) setQuery('');

    const userMsg = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: userText,
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsGenerating(true);
    setStreamingText('');

    const controller = new AbortController();
    abortControllerRef.current = controller;

    const applyStructuredPayload = (data) => {
      if (data.conversation_id) {
        setActiveConversationId(data.conversation_id);
      }
      if (data.service_analysis) {
        setAnalysis(data.service_analysis);
        if (data.service_analysis.suggested_action) {
          setActionType(data.service_analysis.suggested_action);
        }
      }
      if (data.generated_draft?.selected_letter) {
        setGeneratedLetter(data.generated_draft.selected_letter);
        setRightTab('builder');
      }

      const assistantMsg = {
        id: `ai-${Date.now()}`,
        role: 'assistant',
        content: data.message,
        intent: data.intent,
        language: data.language,
        sources: data.sources || [],
        actions: data.actions || [],
        matched_websites: data.matched_websites || [],
        suggested_followups: data.suggested_followups || [],
        ai_provider: data.ai_provider,
        web_search_used: data.web_search_used,
        web_search_status: data.web_search_status,
        disclaimer: data.disclaimer,
        evidence_status: data.evidence_status,
        evidence_limitations: data.evidence_limitations,
        conflicting_sources: data.conflicting_sources,
        routing_recommendation: data.routing_recommendation || null,
      };
      setMessages((prev) => [...prev, assistantMsg]);
      fetchConversations();

      // Auto-execute explicit safe navigation when explicitly requested and permitted
      if (data.intent === 'website_navigation' && data.actions?.length === 1) {
        const navAction = data.actions[0];
        if (!navAction.requires_confirmation) {
          if (navAction.type === 'navigate_internal') {
            executeAssistantAction(navAction, navigate, {
              onOpenHistory: () => setRightTab('history'),
            });
          } else if (navAction.type === 'open_external_url' && isSafeExternalUrl(navAction.url)) {
            const win = window.open(navAction.url, '_blank', 'noopener,noreferrer');
            if (!win || win.closed) {
              setPopupFallbackUrl(navAction.url);
            }
          }
        }
      }
    };

    try {
      const token = localStorage.getItem('token');
      const activeCode = aiResponseLang === 'auto' ? lang : aiResponseLang;
      const aiLangParam =
        aiResponseLang === 'auto' ? null : getLanguageMeta(activeCode).name;
      const payload = {
        message: userText,
        conversation_id: activeConversationId,
        language_preference: lang,
        ai_language: aiLangParam,
        use_web_search: useWebSearch,
        citizen_details: {
          name: citizenName || 'Citizen Name',
          phone: citizenPhone || '9999999999',
          address: citizenAddress || 'Karnataka, India',
        },
      };

      const response = await fetch(`${API_BASE_URL}/api/assistant/chat/stream`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify(payload),
        signal: controller.signal,
      });

      if (!response.ok || !response.body) {
        // Fallback to standard JSON chat endpoint
        const fallbackRes = await apiClient.post('/api/assistant/chat', payload, {
          signal: controller.signal,
        });
        applyStructuredPayload(fallbackRes.data);
        return;
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';
      let finalDone = null;

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split('\n\n');
        buffer = events.pop() || '';
        for (const evt of events) {
          const line = evt.trim();
          if (!line.startsWith('data:')) continue;
          const jsonStr = line.slice(5).trim();
          if (!jsonStr) continue;
          try {
            const parsed = JSON.parse(jsonStr);
            if (parsed.type === 'delta') {
              setStreamingText((prev) => prev + (parsed.text || ''));
            } else if (parsed.type === 'done' && parsed.data) {
              finalDone = parsed.data;
            }
          } catch {
            // Ignore partial chunk JSON
          }
        }
      }

      setStreamingText('');
      if (finalDone) {
        applyStructuredPayload(finalDone);
      }
    } catch (err) {
      if (err.name === 'AbortError') return;
      console.error(err);
      setStreamingText('');
      setChatError(
        err.response?.data?.detail ||
          t('Unable to process your request right now. Please try again.', 'ಪ್ರಸ್ತುತ ನಿಮ್ಮ ವಿನಂತಿಯನ್ನು ಪ್ರಕ್ರಿಯೆಗೊಳಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ.')
      );
    } finally {
      setIsGenerating(false);
      abortControllerRef.current = null;
    }
  };

  const handleRegenerateLast = () => {
    const lastUser = [...messages].reverse().find((m) => m.role === 'user');
    if (!lastUser) {
      showToast(t('Send a message first to regenerate.', 'ಮರು-ರಚಿಸಲು ಮೊದಲು ಸಂದೇಶ ಕಳುಹಿಸಿ.'));
      return;
    }
    sendMessage(lastUser.content);
  };

  const handleRegenerateDraft = () => {
    const lastUser = [...messages].reverse().find((m) => m.role === 'user');
    if (lastUser) {
      triggerLetterGeneration(lastUser.content, analysis?.service_id, actionType);
    } else {
      showToast(t('Please describe an issue in chat first.', 'ದಯವಿಟ್ಟು ಮೊದಲು ಚಾಟ್‌ನಲ್ಲಿ ಸಮಸ್ಯೆಯನ್ನು ವಿವರಿಸಿ.'));
    }
  };

  const handleSaveToDB = async () => {
    const token = localStorage.getItem('token');
    if (!token) {
      showToast(t('Please login to save petitions.', 'ಉಳಿಸಲು ದಯವಿಟ್ಟು ಲಾಗಿನ್ ಆಗಿ.'));
      return;
    }
    setSaving(true);
    try {
      const lastUserMsg = [...messages].reverse().find((m) => m.role === 'user');
      if (actionType === 'RTI') {
        await apiClient.post('/api/rti', {
          generated_rti: generatedLetter,
          department: analysis?.department || 'Government of Karnataka',
          status: 'SUBMITTED',
        });
      } else {
        await apiClient.post('/api/grievances', {
          service_id: analysis?.service_id || null,
          grievance_text: lastUserMsg?.content || 'Citizen Grievance Draft',
          generated_complaint: generatedLetter,
          status: actionType === 'SAKALA_APPEAL' ? 'DELAYED' : 'PENDING',
          acknowledgment_number: acknowledgmentNumber.trim() || null,
          is_anonymized_consented: consentAnonymized,
        });
      }
      showToast(t('Petition saved successfully to history!', 'ಅರ್ಜಿಯನ್ನು ಇತಿಹಾಸಕ್ಕೆ ಯಶಸ್ವಿಯಾಗಿ ಉಳಿಸಲಾಗಿದೆ!'));
      fetchHistory();
    } catch (err) {
      console.error(err);
      showToast(t('Failed to save petition.', 'ಅರ್ಜಿ ಉಳಿಸಲು ವಿಫಲವಾಗಿದೆ.'));
    } finally {
      setSaving(false);
    }
  };

  const handleDownloadTxt = () => {
    const element = document.createElement('a');
    const file = new Blob([generatedLetter], { type: 'text/plain' });
    element.href = URL.createObjectURL(file);
    element.download = `janadrishti_petition_${actionType}.txt`;
    document.body.appendChild(element);
    element.click();
    document.body.removeChild(element);
  };

  const handleCopyDraft = () => {
    navigator.clipboard?.writeText(generatedLetter);
    showToast(t('Copied to clipboard!', 'ಕ್ಲಿಪ್‌ಬೋರ್ಡ್‌ಗೆ ನಕಲಿಸಲಾಗಿದೆ!'));
  };

  const filteredPortals = portalList.filter((p) => {
    if (!portalSearch.trim()) return true;
    const q = portalSearch.toLowerCase();
    return (
      p.website_name.toLowerCase().includes(q) ||
      p.department.toLowerCase().includes(q) ||
      (p.kannada_names || []).some((k) => k.toLowerCase().includes(q)) ||
      (p.search_keywords || []).some((k) => k.toLowerCase().includes(q))
    );
  });

  return (
    <div className="space-y-4">
      {notification && (
        <div className="p-3.5 bg-amber-500 text-slate-950 font-bold rounded-2xl shadow-lg text-center text-sm">
          {notification}
        </div>
      )}

      {popupFallbackUrl && isSafeExternalUrl(popupFallbackUrl) && (
        <div className="p-4 bg-emerald-500/10 border border-emerald-500/30 rounded-2xl flex flex-wrap items-center justify-between gap-3">
          <span className="text-sm font-semibold text-emerald-700 dark:text-emerald-300">
            {t('Popup was blocked by your browser. Click below to open the verified portal:', 'ನಿಮ್ಮ ಬ್ರೌಸರ್ ಸ್ವಯಂಚಾಲಿತ ಟ್ಯಾಬ್ ತೆರೆಯುವುದನ್ನು ತಡೆದಿದೆ. ತೆರೆಯಲು ಕೆಳಗೆ ಕ್ಲಿಕ್ ಮಾಡಿ:')}
          </span>
          <a
            href={popupFallbackUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs rounded-xl"
          >
            <ExternalLink size={14} />
            <span>{popupFallbackUrl}</span>
          </a>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left/Main AI Chat Workspace with Conversation Sidebar */}
        <div className="lg:col-span-7 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl overflow-hidden shadow-xl flex h-[640px]">
          {/* Conversations History Rail */}
          <aside
            className={`${
              showSidebar ? 'flex' : 'hidden'
            } md:flex flex-col w-44 xl:w-52 border-r border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/70 shrink-0`}
          >
            <div className="p-3 border-b border-slate-200 dark:border-slate-800">
              <button
                type="button"
                onClick={handleNewChat}
                className="w-full py-2 px-3 bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold rounded-xl text-xs flex items-center justify-center gap-1.5 transition-all"
              >
                <Plus size={15} />
                <span>{t('New Chat', 'ಹೊಸ ಚಾಟ್')}</span>
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-2 space-y-1">
              <p className="px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                {t('Chat History', 'ಚಾಟ್ ಇತಿಹಾಸ')}
              </p>
              {conversations.length === 0 ? (
                <p className="px-2 py-3 text-xs text-slate-400 italic">
                  {t('No saved chats yet.', 'ಇನ್ನೂ ಯಾವುದೇ ಚಾಟ್‌ಗಳಿಲ್ಲ.')}
                </p>
              ) : (
                conversations.map((conv) => (
                  <div
                    key={conv.conversation_id}
                    onClick={() => loadConversation(conv.conversation_id)}
                    className={`group p-2 rounded-xl cursor-pointer text-xs flex items-center justify-between gap-1 transition-all ${
                      activeConversationId === conv.conversation_id
                        ? 'bg-amber-500/15 text-amber-700 dark:text-amber-300 font-semibold'
                        : 'hover:bg-slate-200/60 dark:hover:bg-slate-800/60 text-slate-600 dark:text-slate-300'
                    }`}
                  >
                    {editingConvId === conv.conversation_id ? (
                      <div className="flex items-center gap-1 w-full" onClick={(e) => e.stopPropagation()}>
                        <input
                          type="text"
                          value={editingTitle}
                          onChange={(e) => setEditingTitle(e.target.value)}
                          className="w-full px-1.5 py-0.5 text-xs rounded border border-amber-500 bg-white dark:bg-slate-950"
                          aria-label="Rename conversation"
                        />
                        <button type="button" onClick={() => handleRenameConversation(conv.conversation_id)} className="text-emerald-500">
                          <Check size={13} />
                        </button>
                        <button type="button" onClick={() => setEditingConvId(null)} className="text-slate-400">
                          <X size={13} />
                        </button>
                      </div>
                    ) : (
                      <>
                        <span className="truncate flex-1">{conv.title}</span>
                        <div className="hidden group-hover:flex items-center gap-1">
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              setEditingConvId(conv.conversation_id);
                              setEditingTitle(conv.title);
                            }}
                            title="Rename"
                            className="text-slate-400 hover:text-amber-500"
                          >
                            <Edit3 size={12} />
                          </button>
                          <button
                            type="button"
                            onClick={(e) => handleDeleteConversation(conv.conversation_id, e)}
                            title="Delete"
                            className="text-slate-400 hover:text-rose-500"
                          >
                            <Trash2 size={12} />
                          </button>
                        </div>
                      </>
                    )}
                  </div>
                ))
              )}
            </div>
          </aside>

          {/* Main Chat Stream */}
          <div className="flex-1 flex flex-col min-w-0">
            {/* Chat Header */}
            <div className="bg-slate-900 text-white px-4 py-3 flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <button
                  type="button"
                  onClick={() => setShowSidebar((s) => !s)}
                  className="md:hidden p-1.5 rounded-lg bg-slate-800 text-slate-300"
                  title="Toggle chat history"
                >
                  <MessageSquare size={15} />
                </button>
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse shrink-0"></span>
                <h3 className="font-extrabold text-xs sm:text-sm tracking-wider uppercase truncate">
                  {ti('nav.aiAssistant')}
                </h3>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={aiResponseLang}
                  onChange={(e) => setAiResponseLang(e.target.value)}
                  aria-label={ti('common.aiLanguage')}
                  title={ti('common.aiLanguage')}
                  className="px-2 py-1 rounded-full text-[10px] font-bold bg-slate-800 border border-slate-700 text-slate-200 max-w-[140px]"
                >
                  <option value="auto">{ti('common.aiLanguage')}: {ti('common.interfaceLanguage')}</option>
                  {enabledLanguages.map((item) => (
                    <option key={item.code} value={item.code}>
                      {item.nativeName} ({item.name})
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => setUseWebSearch((v) => !v)}
                  className={`px-2.5 py-1 rounded-full text-[10px] font-bold flex items-center gap-1 border transition-all ${
                    useWebSearch
                      ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300'
                      : 'bg-slate-800 border-slate-700 text-slate-400'
                  }`}
                  title="Toggle Live Web Search"
                >
                  <Globe size={11} />
                  <span>{useWebSearch ? t('Web Search: ON', 'ವೆಬ್ ಹುಡುಕಾಟ: ಆನ್') : t('Web Search: OFF', 'ವೆಬ್ ಹುಡುಕಾಟ: ಆಫ್')}</span>
                </button>
              </div>
            </div>

            {/* Messages */}
            <div className="flex-1 p-4 sm:p-5 overflow-y-auto space-y-4">
              {messages.map((msg) => {
                const displayContent =
                  msg.id === 'welcome' ? (lang === 'kn' ? msg.contentKn : msg.contentEn) : msg.content;
                const isUser = msg.role === 'user';
                return (
                  <div key={msg.id} className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
                    <div
                      className={`max-w-[92%] rounded-2xl px-4 py-3 space-y-3 ${
                        isUser
                          ? 'bg-amber-500 text-slate-950 font-medium rounded-tr-none text-sm'
                          : 'bg-slate-100 dark:bg-slate-900 text-slate-800 dark:text-slate-100 rounded-tl-none border border-slate-200 dark:border-slate-800'
                      }`}
                    >
                      {isUser ? (
                        <p className="whitespace-pre-line">{displayContent}</p>
                      ) : (
                        <>
                          {/* Status badges */}
                          {(msg.intent || msg.ai_provider) && (
                            <div className="flex flex-wrap items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider">
                              {msg.intent && (
                                <span className="px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-600 dark:text-amber-400">
                                  {msg.intent.replace(/_/g, ' ')}
                                </span>
                              )}
                              {msg.ai_provider && (
                                <span className="px-2 py-0.5 rounded-full bg-slate-200 dark:bg-slate-800 text-slate-500 dark:text-slate-400">
                                  {msg.ai_provider === 'gemini' ? 'Gemini LLM' : 'Grounded Mode'}
                                </span>
                              )}
                              {msg.web_search_used && (
                                <span className="px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
                                  Live Search
                                </span>
                              )}
                            </div>
                          )}

                          <MarkdownMessage content={displayContent} />

                          {/* Matched Official Website Cards */}
                          {msg.matched_websites && msg.matched_websites.length > 0 && (
                            <div className="space-y-2 pt-1">
                              {msg.matched_websites.map((site, idx) => (
                                <div
                                  key={idx}
                                  className="p-3 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-1.5"
                                >
                                  <div className="flex items-center justify-between gap-2">
                                    <span className="font-bold text-xs text-slate-900 dark:text-white flex items-center gap-1.5">
                                      <ShieldCheck
                                        size={14}
                                        className={site.is_official ? 'text-emerald-500' : 'text-amber-500'}
                                      />
                                      {site.website_name}
                                    </span>
                                    <span
                                      className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                                        site.is_official
                                          ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
                                          : 'bg-amber-500/10 text-amber-600 dark:text-amber-400'
                                      }`}
                                    >
                                      {site.is_official ? 'Verified Official Portal' : 'Public Website'}
                                    </span>
                                  </div>
                                  <p className="text-[11px] text-slate-500 dark:text-slate-400">{site.description}</p>
                                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                                    <span className="text-slate-400">Verified: {site.verification_date}</span>
                                    {isSafeExternalUrl(site.verified_url) && (
                                      <a
                                        href={site.verified_url}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="inline-flex items-center gap-1 font-bold text-amber-600 dark:text-amber-400 hover:underline"
                                      >
                                        <span>Open Portal</span>
                                        <ExternalLink size={12} />
                                      </a>
                                    )}
                                  </div>
                                </div>
                              ))}
                            </div>
                          )}

                          {/* Interactive Action Buttons */}
                          {msg.actions && msg.actions.length > 0 && (
                            <div className="flex flex-wrap gap-2 pt-1">
                              {msg.actions.map((act, idx) => (
                                <button
                                  key={idx}
                                  type="button"
                                  onClick={() => handleActionClick(act)}
                                  className="px-3 py-1.5 rounded-xl bg-slate-900 dark:bg-amber-500 text-white dark:text-slate-950 hover:opacity-90 text-xs font-bold inline-flex items-center gap-1.5 transition-all"
                                >
                                  {act.type === 'open_external_url' && <ExternalLink size={12} />}
                                  <span>{act.label}</span>
                                </button>
                              ))}
                            </div>
                          )}

                          {/* Evidence Quality Status & Limitations */}
                          {msg.evidence_status && (
                            <div className="text-[11px] flex flex-wrap items-center gap-2 pt-1">
                              <span
                                className={`px-2 py-0.5 rounded-full font-bold ${
                                  msg.evidence_status === 'Verified supporting evidence'
                                    ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400'
                                    : msg.evidence_status === 'Conflicting information'
                                      ? 'bg-rose-500/15 text-rose-600 dark:text-rose-400'
                                      : 'bg-amber-500/15 text-amber-600 dark:text-amber-400'
                                }`}
                              >
                                {msg.evidence_status}
                              </span>
                              {msg.evidence_limitations && (
                                <span className="text-slate-500 dark:text-slate-400">{msg.evidence_limitations}</span>
                              )}
                            </div>
                          )}

                          {/* Intelligent Grievance Routing Card */}
                          {msg.routing_recommendation?.primary_recommendation && (
                            <div className="p-3 rounded-2xl bg-indigo-50/70 dark:bg-indigo-950/30 border border-indigo-200 dark:border-indigo-800 space-y-1.5 text-[11px]">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span className="font-extrabold uppercase tracking-wider text-indigo-700 dark:text-indigo-300">
                                  Recommended Mechanism: {msg.routing_recommendation.primary_recommendation.title || msg.routing_recommendation.primary_recommendation.mechanism}
                                </span>
                                {(msg.routing_recommendation.primary_recommendation.official_portal_url || msg.routing_recommendation.primary_recommendation.portal_url) &&
                                  isSafeExternalUrl(msg.routing_recommendation.primary_recommendation.official_portal_url || msg.routing_recommendation.primary_recommendation.portal_url) && (
                                    <a
                                      href={msg.routing_recommendation.primary_recommendation.official_portal_url || msg.routing_recommendation.primary_recommendation.portal_url}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      className="font-bold text-amber-600 dark:text-amber-400 hover:underline"
                                    >
                                      Open Portal
                                    </a>
                                  )}
                              </div>
                              <p className="text-slate-700 dark:text-slate-200 leading-relaxed">
                                {msg.routing_recommendation.primary_recommendation.reason || msg.routing_recommendation.primary_recommendation.why_appropriate}
                              </p>
                              {msg.routing_recommendation.lokayukta_guidance && (
                                <p className="text-[10px] text-amber-700 dark:text-amber-300">
                                  <strong>Lokayukta Guidance:</strong> {msg.routing_recommendation.lokayukta_guidance}
                                </p>
                              )}
                              {Array.isArray(msg.routing_recommendation.uncertainties) &&
                                msg.routing_recommendation.uncertainties.length > 0 && (
                                  <p className="text-[10px] text-slate-500 dark:text-slate-400">
                                    <strong>Verification Note:</strong> {msg.routing_recommendation.uncertainties[0]}
                                  </p>
                                )}
                            </div>
                          )}

                          {/* Source Citations (User-Friendly Authoritative Evidence Cards) */}
                          {msg.sources && msg.sources.length > 0 && (
                            <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-1.5">
                              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">
                                {t('Verified Sources & References', 'ಪರಿಶೀಲಿಸಿದ ಮೂಲಗಳು ಮತ್ತು ಉಲ್ಲೇಖಗಳು')}
                              </span>
                              <div className="space-y-1.5">
                                {msg.sources.map((src, idx) => (
                                  <details
                                    key={idx}
                                    className="p-2 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-[11px]"
                                  >
                                    <summary className="cursor-pointer font-semibold flex items-center justify-between gap-2">
                                      <span className="inline-flex items-center gap-1.5 truncate">
                                        <span
                                          className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                                            src.is_official ? 'bg-emerald-500' : 'bg-amber-500'
                                          }`}
                                        />
                                        <span className="truncate">{src.document_title || src.title}</span>
                                      </span>
                                      {(src.effective_date || src.date) && (
                                        <span className="text-[10px] text-slate-400 shrink-0">
                                          {src.effective_date || src.date}
                                        </span>
                                      )}
                                    </summary>
                                    <div className="mt-1.5 pt-1.5 border-t border-slate-100 dark:border-slate-900 space-y-1 text-slate-600 dark:text-slate-300">
                                      {src.issuing_authority && (
                                        <div><strong>Authority:</strong> {src.issuing_authority}</div>
                                      )}
                                      {(src.section_or_clause || src.page_number) && (
                                        <div>
                                          {src.section_or_clause && <span><strong>Section:</strong> {src.section_or_clause}</span>}
                                          {src.page_number && <span className="ml-2"><strong>Page:</strong> {src.page_number}</span>}
                                        </div>
                                      )}
                                      {(src.excerpt || src.snippet) && (
                                        <p className="text-[11px] leading-relaxed">{src.excerpt || src.snippet}</p>
                                      )}
                                      {src.url && isSafeExternalUrl(src.url) && (
                                        <a
                                          href={src.url}
                                          target="_blank"
                                          rel="noopener noreferrer"
                                          className="inline-flex items-center gap-1 text-amber-600 dark:text-amber-400 font-bold hover:underline"
                                        >
                                          <span>Open Official Source</span>
                                        </a>
                                      )}
                                    </div>
                                  </details>
                                ))}
                              </div>
                            </div>
                          )}

                          {/* Suggested followups */}
                          {msg.suggested_followups && msg.suggested_followups.length > 0 && (
                            <div className="flex flex-wrap gap-1.5 pt-1">
                              {msg.suggested_followups.map((fup, idx) => (
                                <button
                                  key={idx}
                                  type="button"
                                  onClick={() => sendMessage(fup)}
                                  className="px-2.5 py-1 rounded-full bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-700 hover:border-amber-500 text-[11px] text-slate-600 dark:text-slate-300 font-medium transition-all inline-flex items-center gap-1"
                                >
                                  <Sparkles size={10} className="text-amber-500" />
                                  <span>{fup}</span>
                                </button>
                              ))}
                            </div>
                          )}

                          {/* Message Utility Bar: Copy, Read Aloud, Regenerate */}
                          {msg.id !== 'welcome' && (
                            <div className="flex items-center gap-3 pt-1 text-[11px] text-slate-400">
                              <button
                                type="button"
                                onClick={() => {
                                  navigator.clipboard?.writeText(displayContent);
                                  showToast(t('Response copied!', 'ಉತ್ತರವನ್ನು ನಕಲಿಸಲಾಗಿದೆ!'));
                                }}
                                className="inline-flex items-center gap-1 hover:text-amber-500"
                              >
                                <Copy size={12} />
                                <span>{t('Copy', 'ನಕಲಿಸಿ')}</span>
                              </button>
                              <button
                                type="button"
                                onClick={() => toggleSpeakMessage(msg.id, displayContent)}
                                className="inline-flex items-center gap-1 hover:text-amber-500"
                              >
                                {speakingMsgId === msg.id ? <VolumeX size={12} /> : <Volume2 size={12} />}
                                <span>{speakingMsgId === msg.id ? t('Stop', 'ನಿಲ್ಲಿಸಿ') : t('Read Aloud', 'ಓದಿ ಹೇಳಿ')}</span>
                              </button>
                              <button
                                type="button"
                                onClick={handleRegenerateLast}
                                className="inline-flex items-center gap-1 hover:text-amber-500"
                              >
                                <RotateCcw size={12} />
                                <span>{t('Regenerate', 'ಮರು-ರಚಿಸಿ')}</span>
                              </button>
                            </div>
                          )}
                        </>
                      )}
                    </div>
                  </div>
                );
              })}

              {isGenerating && (
                <div className="flex justify-start">
                  <div className="max-w-[90%] bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl rounded-tl-none px-4 py-3 space-y-2">
                    {streamingText ? (
                      <MarkdownMessage content={streamingText} />
                    ) : (
                      <div className="flex items-center gap-2 text-xs text-slate-400">
                        <span className="w-2 h-2 bg-amber-500 rounded-full animate-bounce"></span>
                        <span className="w-2 h-2 bg-amber-500 rounded-full animate-bounce [animation-delay:0.2s]"></span>
                        <span className="w-2 h-2 bg-amber-500 rounded-full animate-bounce [animation-delay:0.4s]"></span>
                        <span>{t('Thinking & checking verified sources...', 'ಪರಿಶೀಲಿಸಿದ ಮೂಲಗಳನ್ನು ಹುಡುಕಲಾಗುತ್ತಿದೆ...')}</span>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {chatError && (
                <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-500 text-xs font-medium flex items-center gap-2">
                  <AlertTriangle size={14} />
                  <span>{chatError}</span>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>

            {/* Phase 9 Voice Privacy Notice, Live Listening Status, Error Feedback & Editable Transcript Preview */}
            {listening && (
              <div
                role="status"
                data-testid="voice-listening-banner"
                className="mx-3 mb-2 px-3 py-2 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs flex items-center justify-between gap-2"
              >
                <span className="font-bold text-rose-600 dark:text-rose-400 flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-rose-500 animate-ping" />
                  <span>{ti('assistant.listening')} ({VOICE_LOCALE_MAP[voiceInputLang] || 'en-IN'}) — {ti('assistant.speakNow')}</span>
                </span>
                <button
                  type="button"
                  onClick={() => stopOrCancelSpeechRecognition(false)}
                  className="px-2.5 py-1 rounded-lg bg-rose-600 text-white font-bold text-[11px]"
                >
                  {ti('common.close')}
                </button>
              </div>
            )}

            {voiceTranscribing && (
              <div
                role="status"
                data-testid="voice-transcribing-banner"
                className="mx-3 mb-2 px-3 py-2 rounded-xl bg-blue-500/10 border border-blue-500/30 text-xs font-semibold text-blue-700 dark:text-blue-300"
              >
                {ti('common.loading')} Transcribing voice snippet...
              </div>
            )}

            {voiceError && (
              <div
                role="alert"
                data-testid="voice-error-banner"
                className="mx-3 mb-2 px-3 py-2 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-700 text-xs text-amber-900 dark:text-amber-200 flex items-center justify-between gap-2"
              >
                <span className="flex items-center gap-1.5">
                  <AlertTriangle size={14} className="shrink-0" />
                  <span>{voiceError}</span>
                </span>
                <button
                  type="button"
                  onClick={() => setVoiceError('')}
                  className="text-slate-500 hover:text-slate-800 dark:hover:text-white font-bold px-1"
                >
                  ✕
                </button>
              </div>
            )}

            {voicePrivacyNoticeOpen && (
              <div role="dialog" aria-label="Voice Input Privacy Notice" className="mx-3 mb-2 p-3 rounded-2xl bg-amber-50 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-700 text-xs space-y-2">
                <p className="font-bold text-amber-900 dark:text-amber-200 flex items-center gap-1.5">
                  <ShieldCheck size={14} /> Voice Recording Privacy Notice
                </p>
                <p className="text-amber-900/90 dark:text-amber-100 leading-relaxed">{getVoicePrivacyNotice()}</p>
                <div className="flex flex-wrap items-center gap-2">
                  <label className="text-[11px] font-semibold">{ti('common.voiceInputLanguage')}:</label>
                  <select
                    aria-label="Voice recognition language"
                    value={voiceInputLang}
                    onChange={(e) => setVoiceInputLang(e.target.value)}
                    className="px-2 py-1 rounded-lg border border-amber-300 dark:border-amber-700 bg-white dark:bg-slate-900 text-xs"
                  >
                    {enabledLanguages.map((item) => (
                      <option key={item.code} value={item.code}>
                        {item.nativeName} ({VOICE_LOCALE_MAP[item.code] || 'en-IN'})
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    onClick={() => {
                      setVoicePrivacyAccepted(true);
                      setVoicePrivacyNoticeOpen(false);
                      beginSpeechRecording();
                    }}
                    className="px-3 py-1 rounded-lg bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold"
                  >
                    Acknowledge &amp; Start Recording
                  </button>
                  <button
                    type="button"
                    onClick={() => setVoicePrivacyNoticeOpen(false)}
                    className="px-3 py-1 rounded-lg border border-slate-300 dark:border-slate-700 font-semibold"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            )}

            {voiceDraftTranscript && (
              <div className="mx-3 mb-2 p-3 rounded-2xl bg-blue-50 dark:bg-blue-950/40 border border-blue-200 dark:border-blue-800 text-xs space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-blue-900 dark:text-blue-200">Editable Voice Transcript (Review before sending)</span>
                  <button type="button" onClick={() => setVoiceDraftTranscript('')} className="text-slate-500 hover:text-rose-500 font-semibold">
                    Cancel
                  </button>
                </div>
                <textarea
                  rows={2}
                  aria-label="Editable voice transcript"
                  value={voiceDraftTranscript}
                  onChange={(e) => setVoiceDraftTranscript(e.target.value)}
                  className="w-full p-2 rounded-xl border border-blue-200 dark:border-blue-800 bg-white dark:bg-slate-900 text-xs"
                />
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      const confirmed = voiceDraftTranscript.trim();
                      setVoiceDraftTranscript('');
                      if (confirmed) sendMessage(confirmed);
                    }}
                    className="px-3 py-1 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-bold"
                  >
                    Confirm &amp; Submit
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setQuery(voiceDraftTranscript);
                      setVoiceDraftTranscript('');
                    }}
                    className="px-3 py-1 rounded-lg border border-blue-300 dark:border-blue-700 font-semibold"
                  >
                    Move to Input Box
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setVoiceDraftTranscript('');
                      beginSpeechRecording();
                    }}
                    className="px-3 py-1 rounded-lg border border-slate-300 dark:border-slate-700 font-semibold"
                  >
                    Retry Recording
                  </button>
                </div>
              </div>
            )}

            {speakingMsgId && (
              <div className="mx-3 mb-2 px-3 py-1.5 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-xs flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-emerald-700 dark:text-emerald-300">
                  {ttsPaused ? 'Audio playback paused' : 'Reading response aloud...'}
                </span>
                <div className="flex items-center gap-2">
                  <label className="text-[11px]">{ti('assistant.speedLabel')}</label>
                  <select
                    aria-label="Speech playback speed"
                    value={ttsRate}
                    onChange={(e) => setTtsRate(Number(e.target.value))}
                    className="px-1.5 py-0.5 rounded border border-emerald-300 dark:border-emerald-700 bg-white dark:bg-slate-900 text-[11px]"
                  >
                    <option value={0.8}>0.8x</option>
                    <option value={1.0}>1.0x</option>
                    <option value={1.25}>1.25x</option>
                  </select>
                  <button type="button" onClick={togglePauseResumeTts} className="px-2 py-0.5 rounded bg-emerald-600 text-white font-bold">
                    {ttsPaused ? 'Resume' : 'Pause'}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      window.speechSynthesis?.cancel();
                      setSpeakingMsgId(null);
                      setTtsPaused(false);
                    }}
                    className="px-2 py-0.5 rounded bg-rose-600 text-white font-bold"
                  >
                    Stop
                  </button>
                </div>
              </div>
            )}

            {/* Chat Input Bar */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendMessage();
              }}
              className="p-3 bg-slate-50 dark:bg-slate-900/60 border-t border-slate-200 dark:border-slate-800 flex items-center gap-2"
            >
              <button
                type="button"
                onClick={startSpeechRecognition}
                aria-label={listening ? 'Stop voice recording' : 'Start voice input'}
                className={`p-2.5 rounded-xl border transition-all ${
                  listening
                    ? 'bg-rose-500 text-white border-rose-600 animate-pulse'
                    : 'bg-white dark:bg-slate-950 border-slate-200 dark:border-slate-800 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-900'
                }`}
                title="Voice Input / ಧ್ವನಿ"
              >
                {listening ? <MicOff size={18} /> : <Mic size={18} />}
              </button>

              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={ti('citizen.askAnythingPlaceholder')}
                className="flex-1 min-w-0 px-3.5 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 focus:outline-none focus:border-amber-500 text-sm"
              />

              {isGenerating ? (
                <button
                  type="button"
                  onClick={handleStopGeneration}
                  className="px-3.5 py-2.5 bg-rose-600 hover:bg-rose-500 text-white rounded-xl text-xs font-bold flex items-center gap-1.5"
                >
                  <Square size={14} />
                  <span>{ti('citizen.stopGenerating')}</span>
                </button>
              ) : (
                <button
                  type="submit"
                  aria-label={ti('citizen.sendMessage')}
                  className="p-2.5 bg-slate-900 dark:bg-amber-500 hover:opacity-90 text-white dark:text-slate-950 rounded-xl shadow-md flex items-center justify-center"
                >
                  <Send size={18} />
                </button>
              )}
            </form>
          </div>
        </div>

        {/* Right Side: Tabbed Citizen Workspace (Draft Builder, History, Verified Portals) */}
        <div className="lg:col-span-5 space-y-4">
          {/* Tab Switcher */}
          <div className="grid grid-cols-3 gap-1.5 p-1 bg-slate-200/70 dark:bg-slate-900 rounded-2xl text-xs font-bold">
            <button
              type="button"
              onClick={() => setRightTab('builder')}
              className={`py-2 px-2 rounded-xl flex items-center justify-center gap-1.5 transition-all ${
                rightTab === 'builder'
                  ? 'bg-white dark:bg-slate-950 text-amber-600 dark:text-amber-400 shadow-sm'
                  : 'text-slate-500'
              }`}
            >
              <FileText size={14} />
              <span>{t('Draft Builder', 'ಅರ್ಜಿ ಡ್ರಾಫ್ಟ್')}</span>
            </button>
            <button
              type="button"
              onClick={() => setRightTab('history')}
              className={`py-2 px-2 rounded-xl flex items-center justify-center gap-1.5 transition-all ${
                rightTab === 'history'
                  ? 'bg-white dark:bg-slate-950 text-amber-600 dark:text-amber-400 shadow-sm'
                  : 'text-slate-500'
              }`}
            >
              <History size={14} />
              <span>{t('History', 'ಇತಿಹಾಸ')}</span>
            </button>
            <button
              type="button"
              onClick={() => setRightTab('portals')}
              className={`py-2 px-2 rounded-xl flex items-center justify-center gap-1.5 transition-all ${
                rightTab === 'portals'
                  ? 'bg-white dark:bg-slate-950 text-amber-600 dark:text-amber-400 shadow-sm'
                  : 'text-slate-500'
              }`}
            >
              <Globe size={14} />
              <span>{t('Portals (22+)', 'ಪೋರ್ಟಲ್‌ಗಳು')}</span>
            </button>
          </div>

          {rightTab === 'builder' && (
            <div className="space-y-4">
              {analysis && (
                <div className="bg-slate-900 text-white border border-slate-800 rounded-3xl p-5 space-y-3 shadow-xl">
                  <div className="flex items-center gap-3 border-b border-slate-800 pb-3">
                    <Landmark size={20} className="text-amber-500" />
                    <div>
                      <h4 className="font-bold text-sm text-amber-500 uppercase">{analysis.service_name}</h4>
                      <p className="text-xs text-slate-400">{analysis.department}</p>
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-3 text-sm">
                    <div className="bg-slate-950 p-3 rounded-xl border border-slate-800">
                      <span className="text-[10px] text-slate-500 font-bold block uppercase">{t('SLA Timeline', 'ಸಕಾಲ ಗಡುವು')}</span>
                      <span className="font-extrabold text-lg text-white">{analysis.sakala_deadline_days} {t('Days', 'ದಿನಗಳು')}</span>
                    </div>
                    <div className="bg-slate-950 p-3 rounded-xl border border-slate-800">
                      <span className="text-[10px] text-slate-500 font-bold block uppercase">{t('Statutory Right', 'ಕಾನೂನು ಹಕ್ಕು')}</span>
                      <span className="text-xs font-semibold text-emerald-400 block mt-1">{t('Sakala Guaranteed', 'ಖಾತರಿಪಡಿಸಲಾಗಿದೆ')}</span>
                    </div>
                  </div>
                  {analysis.entitlement && (
                    <p className="text-xs text-slate-300 leading-relaxed">{analysis.entitlement}</p>
                  )}
                </div>
              )}

              <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-5 shadow-xl space-y-4">
                <div className="border-b border-slate-100 dark:border-slate-800 pb-3 flex justify-between items-center">
                  <h4 className="font-extrabold text-sm tracking-wider text-slate-900 dark:text-white uppercase flex items-center gap-1.5">
                    <FileText size={17} className="text-amber-500" />
                    <span>{t('Petition Draft Builder', 'ಅರ್ಜಿ ಡ್ರಾಫ್ಟ್ ಬಿಲ್ಡರ್')}</span>
                  </h4>
                  {generatedLetter && (
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-500 uppercase">
                      {t('Ready', 'ಸಿದ್ಧ')}
                    </span>
                  )}
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1">
                    <label className="text-[10px] font-bold text-slate-400 uppercase">{t('Your Name', 'ಹೆಸರು')}</label>
                    <input
                      type="text"
                      value={citizenName}
                      onChange={(e) => setCitizenName(e.target.value)}
                      placeholder={t('Your Name', 'ಹೆಸರು')}
                      className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-[10px] font-bold text-slate-400 uppercase">{t('Your Phone', 'ದೂರವಾಣಿ')}</label>
                    <input
                      type="text"
                      value={citizenPhone}
                      onChange={(e) => setCitizenPhone(e.target.value)}
                      placeholder={t('Your Phone', 'ದೂರವಾಣಿ')}
                      className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs"
                    />
                  </div>
                  <div className="col-span-2 space-y-1">
                    <label className="text-[10px] font-bold text-slate-400 uppercase">{t('Your Address', 'ವಿಳಾಸ')}</label>
                    <input
                      type="text"
                      value={citizenAddress}
                      onChange={(e) => setCitizenAddress(e.target.value)}
                      placeholder={t('Your Address', 'ವಿಳಾಸ')}
                      className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs"
                    />
                  </div>
                  <div className="col-span-2 space-y-1">
                    <label className="text-[10px] font-bold text-slate-400 uppercase">
                      {t('Sakala / Portal Acknowledgment No. (Optional)', 'ಸ್ವೀಕೃತಿ / GSC ಸಂಖ್ಯೆ (ಐಚ್ಛಿಕ)')}
                    </label>
                    <input
                      type="text"
                      value={acknowledgmentNumber}
                      onChange={(e) => setAcknowledgmentNumber(e.target.value)}
                      placeholder={ti('sakala.gscPlaceholder')}
                      className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs rtl-keep-ltr"
                    />
                  </div>
                </div>

                <div className="space-y-1">
                  <label className="text-[10px] font-bold text-slate-400 uppercase block">{t('Document Format', 'ಅರ್ಜಿಯ ವಿಧಾನ')}</label>
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    {[
                      { id: 'SAKALA_APPEAL', label: 'Sakala Appeal (F1)' },
                      { id: 'IPGRS', label: 'Janaspandana / iPGRS' },
                      { id: 'RTI', label: 'RTI App (6-1)' },
                      { id: 'LOKAYUKTA', label: 'Lokayukta Grievance' },
                    ].map((opt) => (
                      <button
                        key={opt.id}
                        type="button"
                        onClick={() => {
                          setActionType(opt.id);
                          const lastUser = [...messages].reverse().find((m) => m.role === 'user');
                          if (lastUser) {
                            triggerLetterGeneration(lastUser.content, analysis?.service_id, opt.id);
                          }
                        }}
                        className={`py-2 px-3 rounded-xl border transition-all text-left font-semibold ${
                          actionType === opt.id
                            ? 'border-amber-500 bg-amber-500/10 text-amber-600 dark:text-amber-400'
                            : 'border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-900 text-slate-500 dark:text-slate-400'
                        }`}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                </div>

                <label className="flex items-start gap-2 text-[11px] text-slate-500 dark:text-slate-400 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={consentAnonymized}
                    onChange={(e) => setConsentAnonymized(e.target.checked)}
                    className="mt-0.5 rounded border-slate-300"
                  />
                  <span>
                    {t(
                      'Consent to anonymized transparency analytics (masks phone/ID/email before saving).',
                      'ಅನಾಮಧೇಯ ಪಾರದರ್ಶಕತೆ ವಿಶ್ಲೇಷಣೆಗೆ ಸಮ್ಮತಿ (ಉಳಿಸುವ ಮೊದಲು ವೈಯಕ್ತಿಕ ಸಂಖ್ಯೆಗಳನ್ನು ಮರೆಮಾಡುತ್ತದೆ).'
                    )}
                  </span>
                </label>

                <div className="relative">
                  {draftGenerating ? (
                    <div className="w-full h-44 bg-slate-50 dark:bg-slate-900/50 rounded-2xl border border-slate-200 dark:border-slate-800 flex flex-col items-center justify-center text-xs text-slate-400 gap-2">
                      <span className="w-6 h-6 border-2 border-amber-500 border-t-transparent rounded-full animate-spin"></span>
                      <span>{t('Synthesizing official template...', 'ಅರ್ಜಿ ನಮೂನೆಯನ್ನು ಸಿದ್ಧಪಡಿಸಲಾಗುತ್ತಿದೆ...')}</span>
                    </div>
                  ) : generatedLetter ? (
                    <textarea
                      value={generatedLetter}
                      onChange={(e) => setGeneratedLetter(e.target.value)}
                      className="w-full h-44 bg-slate-50 dark:bg-slate-900/50 rounded-2xl border border-slate-200 dark:border-slate-800 p-3.5 text-xs font-mono leading-relaxed focus:outline-none focus:border-amber-500"
                    />
                  ) : (
                    <div className="w-full h-44 bg-slate-50 dark:bg-slate-900/30 rounded-2xl border border-slate-200 dark:border-slate-800 border-dashed flex flex-col items-center justify-center text-xs text-slate-400 text-center px-6 gap-2">
                      <HelpCircle size={26} />
                      <p>{t('Describe a delayed service or ask to draft a grievance/RTI to populate this builder.', 'ವಿಳಂಬವಾದ ಸೇವೆಯ ಕುರಿತು ಕೇಳಿದ ನಂತರ ಅರ್ಜಿ ಇಲ್ಲಿ ಕಾಣಿಸುತ್ತದೆ.')}</p>
                      <button
                        type="button"
                        onClick={handleRegenerateDraft}
                        className="px-3 py-1.5 rounded-lg bg-amber-500/10 text-amber-600 dark:text-amber-400 font-bold"
                      >
                        {t('Build Draft from Last Message', 'ಕೊನೆಯ ಸಂದೇಶದಿಂದ ಡ್ರಾಫ್ಟ್ ರಚಿಸಿ')}
                      </button>
                    </div>
                  )}
                </div>

                {generatedLetter && (
                  <div className="grid grid-cols-3 gap-2 text-xs font-bold pt-1">
                    <button
                      type="button"
                      onClick={handleCopyDraft}
                      className="py-2 rounded-xl border border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-900 flex items-center justify-center gap-1"
                    >
                      <Copy size={13} />
                      <span>{t('Copy', 'ನಕಲಿಸಿ')}</span>
                    </button>
                    <button
                      type="button"
                      onClick={handleDownloadTxt}
                      className="py-2 rounded-xl border border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-900 flex items-center justify-center gap-1"
                    >
                      <Download size={13} />
                      <span>{t('Download', 'ಡೌನ್‌ಲೋಡ್')}</span>
                    </button>
                    <button
                      type="button"
                      onClick={handleSaveToDB}
                      disabled={saving}
                      className="py-2 rounded-xl bg-slate-900 dark:bg-amber-500 text-white dark:text-slate-950 flex items-center justify-center gap-1 shadow-md"
                    >
                      <Save size={13} />
                      <span>{saving ? t('Saving...', 'ಉಳಿಸಲಾಗುತ್ತಿದೆ...') : t('Save', 'ಉಳಿಸಿ')}</span>
                    </button>
                  </div>
                )}
              </div>
            </div>
          )}

          {rightTab === 'history' && (
            <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-5 shadow-sm space-y-4 max-h-[590px] overflow-y-auto">
              <h4 className="font-extrabold text-sm tracking-wider text-slate-900 dark:text-white uppercase border-l-4 border-amber-500 pl-2">
                {t('Saved Grievances & RTIs', 'ಉಳಿಸಿದ ದೂರುಗಳು ಮತ್ತು ಆರ್‌ಟಿಐ')}
              </h4>
              {grievanceHistory.length === 0 && rtiHistory.length === 0 ? (
                <p className="text-sm text-slate-400 italic py-4">
                  {t('No saved applications found.', 'ಯಾವುದೇ ಉಳಿಸಿದ ಅರ್ಜಿಗಳು ಕಂಡುಬಂದಿಲ್ಲ.')}
                </p>
              ) : (
                <div className="space-y-3">
                  {grievanceHistory.map((item) => (
                    <div key={`g-${item.grievance_id}`} className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs space-y-1.5">
                      <div className="flex justify-between items-center gap-2">
                        <span className="font-bold text-amber-600 dark:text-amber-400">
                          {item.service_name || 'Grievance'}
                        </span>
                        <span className="px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-600 dark:text-amber-400 font-bold text-[10px]">
                          {item.status}
                        </span>
                      </div>
                      <p className="text-slate-700 dark:text-slate-300 line-clamp-2">{item.grievance_text}</p>
                      <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                        <Clock size={11} />
                        <span>{new Date(item.created_at).toLocaleDateString()}</span>
                        {item.acknowledgment_number && (
                          <span className="font-mono text-emerald-500">Ack: {item.acknowledgment_number}</span>
                        )}
                      </div>
                    </div>
                  ))}
                  {rtiHistory.map((rti) => (
                    <div key={`r-${rti.rti_id}`} className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs space-y-1.5">
                      <div className="flex justify-between items-center gap-2">
                        <span className="font-bold text-indigo-500">RTI — {rti.department}</span>
                        <span className="px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-500 font-bold text-[10px]">
                          {rti.status}
                        </span>
                      </div>
                      <p className="text-slate-700 dark:text-slate-300 line-clamp-2">{rti.generated_rti}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {rightTab === 'portals' && (
            <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-5 shadow-sm space-y-4">
              <div className="space-y-2">
                <h4 className="font-extrabold text-sm tracking-wider text-slate-900 dark:text-white uppercase border-l-4 border-amber-500 pl-2">
                  {t('Verified Government Portals', 'ಪರಿಶೀಲಿತ ಸರ್ಕಾರಿ ಪೋರ್ಟಲ್‌ಗಳು')}
                </h4>
                <input
                  type="text"
                  value={portalSearch}
                  onChange={(e) => setPortalSearch(e.target.value)}
                  placeholder={t('Filter portals (e.g., Seva Sindhu, Sakala, UIDAI)...', 'ಪೋರ್ಟಲ್ ಹುಡುಕಿ...')}
                  className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900"
                />
              </div>

              <div className="space-y-2.5 max-h-[470px] overflow-y-auto pr-1">
                {filteredPortals.map((site) => (
                  <div
                    key={site.slug}
                    className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-slate-900 dark:text-white">{site.website_name}</span>
                      <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 font-bold">
                        Official
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400">{site.description}</p>
                    <div className="flex items-center justify-between pt-1">
                      <span className="text-[10px] text-slate-400">Verified: {site.verification_date}</span>
                      {isSafeExternalUrl(site.verified_url) && (
                        <a
                          href={site.verified_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-amber-600 dark:text-amber-400 font-bold hover:underline"
                        >
                          <span>Visit</span>
                          <ExternalLink size={11} />
                        </a>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default CitizenAssistant;
