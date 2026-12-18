/* ISHONCH Voice Guidance Controller (Web Speech API with graceful fallback) */
(function () {
  "use strict";

  const LANG_LOCALE_MAP = {
    "uz": ["uz-UZ", "uz", "tr-TR", "ru-RU"],
    "uz-cyrl": ["uz-Cyrl-UZ", "uz-UZ", "uz", "ru-RU"],
    "ru": ["ru-RU", "ru"],
  };

  function pickVoice(langCode) {
    if (!("speechSynthesis" in window)) return { voice: null, exact: false };
    const voices = window.speechSynthesis.getVoices() || [];
    const targets = LANG_LOCALE_MAP[langCode] || ["uz-UZ", "ru-RU"];
    for (let i = 0; i < targets.length; i++) {
      const t = targets[i].toLowerCase();
      const found = voices.find(function (v) {
        return v.lang && v.lang.toLowerCase().startsWith(t);
      });
      if (found) {
        const isExact = (langCode === "ru" && found.lang.toLowerCase().startsWith("ru")) ||
          (langCode.startsWith("uz") && found.lang.toLowerCase().startsWith("uz"));
        return { voice: found, exact: isExact };
      }
    }
    return { voice: null, exact: false };
  }

  function initVoiceWidget(widget) {
    const targetId = widget.getAttribute("data-voice-target");
    const langCode = widget.getAttribute("data-voice-lang") || "uz";
    const playBtn = widget.querySelector("[data-voice-play]");
    const pauseBtn = widget.querySelector("[data-voice-pause]");
    const replayBtn = widget.querySelector("[data-voice-replay]");
    const statusEl = widget.querySelector("[data-voice-status]");
    const fallbackEl = widget.querySelector("[data-voice-fallback]");
    const toggleInput = widget.querySelector("[data-voice-toggle]");

    let isPaused = false;

    function getTextToRead() {
      const el = document.getElementById(targetId);
      if (!el) return "";
      return (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
    }

    function setStatus(msg) {
      if (statusEl) statusEl.textContent = msg;
    }

    function stopSpeech() {
      if ("speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
      isPaused = false;
    }

    function speakText() {
      if (toggleInput && !toggleInput.checked) return;
      if (!("speechSynthesis" in window)) {
        if (fallbackEl) fallbackEl.hidden = false;
        return;
      }
      const text = getTextToRead();
      if (!text) return;

      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      const picked = pickVoice(langCode);
      if (picked.voice) {
        utterance.voice = picked.voice;
        utterance.lang = picked.voice.lang;
      } else {
        utterance.lang = langCode === "ru" ? "ru-RU" : "uz-UZ";
      }
      if (!picked.exact && fallbackEl) {
        fallbackEl.hidden = false;
      }
      utterance.rate = 0.92; // Slightly slower and clearer for 40+ learners
      utterance.onstart = function () {
        isPaused = false;
        setStatus(widget.getAttribute("data-label-playing") || "...");
      };
      utterance.onend = function () {
        isPaused = false;
        setStatus(widget.getAttribute("data-label-ready") || "");
      };
      utterance.onerror = function () {
        isPaused = false;
        if (fallbackEl) fallbackEl.hidden = false;
      };
      window.speechSynthesis.speak(utterance);
    }

    if (playBtn) {
      playBtn.addEventListener("click", function () {
        if (!("speechSynthesis" in window)) {
          if (fallbackEl) fallbackEl.hidden = false;
          return;
        }
        if (isPaused && window.speechSynthesis.paused) {
          window.speechSynthesis.resume();
          isPaused = false;
          setStatus(widget.getAttribute("data-label-playing") || "...");
        } else {
          speakText();
        }
      });
    }

    if (pauseBtn) {
      pauseBtn.addEventListener("click", function () {
        if ("speechSynthesis" in window && window.speechSynthesis.speaking) {
          window.speechSynthesis.pause();
          isPaused = true;
          setStatus(widget.getAttribute("data-label-paused") || "");
        }
      });
    }

    if (replayBtn) {
      replayBtn.addEventListener("click", function () {
        speakText();
      });
    }

    if (toggleInput) {
      toggleInput.addEventListener("change", function () {
        if (!toggleInput.checked) {
          stopSpeech();
          setStatus("");
        }
        const buttons = widget.querySelectorAll("button[data-voice-play], button[data-voice-pause], button[data-voice-replay]");
        buttons.forEach(function (b) {
          b.disabled = !toggleInput.checked;
        });
      });
    }

    window.addEventListener("beforeunload", stopSpeech);
  }

  function boot() {
    document.querySelectorAll("[data-voice-widget]").forEach(initVoiceWidget);
  }

  if ("speechSynthesis" in window) {
    window.speechSynthesis.onvoiceschanged = function () {};
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
