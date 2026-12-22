(() => {
  "use strict";

  class IntroScreen {
    constructor(root, options = {}) {
      this.root = root;
      this.duration = Number(options.duration || root.dataset.duration || 3500);
      this.finished = false;
      this.timer = null;
      this.reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      this.logo = root.querySelector("[data-intro-logo]");
      this.wordmark = root.querySelector("[data-intro-wordmark]");
      this.handleSkip = () => this.finish(true);
      this.logo?.addEventListener("error", () => this.showWordmark());
      if (this.logo?.complete && this.logo.naturalWidth === 0) this.showWordmark();
    }

    showWordmark() {
      if (!this.logo) return;
      this.logo.hidden = true;
      if (!this.wordmark) {
        this.wordmark = document.createElement("div");
        this.wordmark.className = "nexus-intro__wordmark";
        this.wordmark.textContent = "NEXUS";
        this.logo.parentElement?.appendChild(this.wordmark);
      }
      this.wordmark.hidden = false;
    }

    start() {
      document.body.classList.add("nexus-intro-active");
      const duration = this.reducedMotion ? 320 : Math.max(800, this.duration - 800);
      this.timer = window.setTimeout(() => this.finish(), duration);
    }

    finish(skip = false) {
      if (this.finished) return;
      this.finished = true;
      window.clearTimeout(this.timer);
      if (skip || this.reducedMotion) {
        this.root.hidden = true;
        document.body.classList.remove("nexus-intro-active");
        window.dispatchEvent(new CustomEvent("nexus:intro-complete"));
        return;
      }
      this.root.classList.add("is-finishing");
      document.body.classList.remove("nexus-intro-active");
      window.setTimeout(() => {
        this.root.hidden = true;
        window.dispatchEvent(new CustomEvent("nexus:intro-complete"));
      }, 800);
    }
  }

  window.NexusIntroScreen = IntroScreen;
  const root = document.querySelector("[data-nexus-intro]");
  if (root) new IntroScreen(root).start();
})();
