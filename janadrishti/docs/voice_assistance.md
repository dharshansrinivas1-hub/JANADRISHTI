# Voice Assistance Implementation & Privacy Safeguards

## Speech Recognition (Input)
Implemented in `frontend/src/utils/voiceService.js` and `frontend/src/pages/CitizenAssistant.jsx` using browser-native Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`):
- **Pre-Recording Privacy Notice:** Clicking the microphone opens a mandatory disclosure dialog explaining that recognition uses the browser's speech engine, raw audio is **never stored on Janadrishti servers**, recording never auto-starts, and microphone permission can be revoked in browser settings.
- **Explicit Controls:** Start, Stop, Cancel (`abort()`), Retry, independent Voice Recognition Language selector (`kn-IN`, `en-IN`, `hi-IN`, `ta-IN`, `te-IN`, `ur-IN`, `ml-IN`, `mr-IN`).
- **Editable Transcript Confirmation:** Recognized speech populates an editable preview box (`Confirm & Submit` / `Move to Input Box` / `Retry Recording` / `Cancel`) and is **never auto-submitted** without user confirmation.

## Text-to-Speech (Output)
Implemented via `window.speechSynthesis` in `CitizenAssistant.jsx`:
- **Dynamic Voice Matching (`findMatchingVoice`):** Checks installed browser/OS voices for the target language prefix; **never silently reads Kannada or other Indic text with an English voice** — if no matching voice is installed, displays an informative notice while preserving text readability.
- **Playback Controls:** Play/Read Aloud, Pause, Resume, Stop, and Speech Speed (`0.8x`, `1.0x`, `1.25x`). Never auto-reads confidential records.

## Supported vs. Unavailable Languages
Browser speech availability is provider- and OS-dependent. Regional languages without browser speech engines (e.g., Tulu, Kodava, Santali, Manipuri, Kashmiri, Sanskrit) are explicitly marked `unavailable` in `/api/languages/capabilities` and retain full text-only accessibility. Optional local Whisper models were evaluated as a future offline alternative but are not bundled as mandatory downloads to preserve lightweight MacBook startup.
