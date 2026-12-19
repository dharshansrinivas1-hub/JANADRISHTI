# Phase 9 Multilingual Architecture — Janadrishti (ಜನದೃಷ್ಟಿ)

## Overview
Janadrishti supports **25 scheduled & regional Indian languages** with **Kannada (`kn`)** as the primary jurisdiction default and independent language controls across:
1. **User Interface (`i18next`):** 25 lazy-loaded JSON bundles (`frontend/src/i18n/locales/*/translation.json`) verified for 100% key parity via Vitest (`app.test.jsx`), plus RTL layout switching (`dir="rtl"`) for Urdu (`ur`) and Kashmiri (`ks`).
2. **AI Conversation (`backend/app/ai/language.py`):** Script + transliteration + code-mixing detection across Kannada (`kn`), Kanglish (`kn-latn`), Hinglish (`hi-latn`), mixed Kannada-English (`mixed`), English (`en`), Devanagari, Tamil, Telugu, Malayalam, Bengali/Assamese, Gujarati, Gurmukhi, Odia, Perso-Arabic, Ol Chiki, and Meitei Mayek, respecting user preferences for short ambiguous queries.
3. **Generated Documents (`document_exporter.py`):** Independent input vs. output document language with HarfBuzz OpenType shaping (`fpdf2`) and BiDi RTL paragraphs (`python-docx`).
4. **Voice Recognition & Output (`frontend/src/utils/voiceService.js`):** Independent voice input language selector and strict voice-matching TTS guard.

*Linguistic Note: Translation key parity guarantees structural completeness, NOT native-speaker legal accuracy. Kannada and English have been prioritized for review; remaining Indian languages require native-speaker legal verification prior to public deployment.*
