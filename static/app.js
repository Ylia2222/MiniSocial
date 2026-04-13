(function () {
  const themeButton = document.getElementById("themeToggle");
  if (themeButton) {
    const isDark = document.documentElement.classList.contains("dark-mode");
    themeButton.setAttribute("aria-checked", String(isDark));
    themeButton.addEventListener("click", () => {
      document.documentElement.classList.toggle("dark-mode");
      const dark = document.documentElement.classList.contains("dark-mode");
      localStorage.setItem("minisocial-theme", dark ? "dark" : "light");
      themeButton.setAttribute("aria-checked", String(dark));
    });
  }

  const openComposeModal = document.getElementById("openComposeModal");
  const closeComposeModal = document.getElementById("closeComposeModal");
  const composeModal = document.getElementById("composeModal");
  const composeModalOverlay = document.getElementById("composeModalOverlay");
  const composeTextarea = document.getElementById("composeContent");

  const setComposeModalState = (isOpen) => {
    if (!composeModal || !composeModalOverlay || !openComposeModal) return;
    composeModal.hidden = !isOpen;
    composeModalOverlay.hidden = !isOpen;
    openComposeModal.setAttribute("aria-expanded", isOpen ? "true" : "false");
    openComposeModal.textContent = isOpen ? "×" : "+";
    if (isOpen && composeTextarea) {
      composeTextarea.focus();
    }
  };

  if (openComposeModal && composeModal && composeModalOverlay) {
    openComposeModal.addEventListener("click", () => {
      setComposeModalState(composeModal.hidden);
    });
    closeComposeModal?.addEventListener("click", () => setComposeModalState(false));
    composeModalOverlay.addEventListener("click", () => setComposeModalState(false));
    setComposeModalState(false);
  }

  document.querySelectorAll("[data-confirm]").forEach((button) => {
    button.addEventListener("click", (event) => {
      if (!confirm(button.getAttribute("data-confirm"))) {
        event.preventDefault();
      }
    });
  });

  document.querySelectorAll(".like-form").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const action = form.getAttribute("action");
      const match = action.match(/\/like-post\/(\d+)/);
      if (!match) return form.submit();
      const postId = match[1];
      const likeButton = form.querySelector("[data-like-button]");
      const article = form.closest(".post");
      const likeCountEl = article ? article.querySelector("[data-like-count]") : null;

      if (likeButton) likeButton.disabled = true;
      try {
        const res = await fetch(`/api/posts/${postId}/like`, { method: "POST" });
        if (!res.ok) return form.submit();
        const payload = await res.json();
        if (!payload.ok) return form.submit();

        form.dataset.liked = payload.liked ? "1" : "0";
        if (likeButton) {
          likeButton.textContent = payload.liked ? "Убрать лайк" : "Лайк";
          likeButton.disabled = false;
        }
        if (likeCountEl) {
          likeCountEl.textContent = `${payload.likes} лайков`;
        }
      } catch (error) {
        form.submit();
      } finally {
        if (likeButton) likeButton.disabled = false;
      }
    });
  });

  const emojiToggle = document.getElementById("emojiToggle");
  const emojiPicker = document.getElementById("emojiPicker");
  const composeEmojiPicker = document.getElementById("composeEmojiPicker");
  if (composeTextarea && emojiToggle && emojiPicker) {
    const setEmojiMenuState = (isOpen) => {
      emojiPicker.hidden = !isOpen;
      emojiToggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
      emojiToggle.textContent = isOpen ? "Эмодзи ▴" : "Эмодзи ▾";
    };

    const insertEmoji = (emoji) => {
      const start = composeTextarea.selectionStart ?? composeTextarea.value.length;
      const end = composeTextarea.selectionEnd ?? composeTextarea.value.length;
      composeTextarea.setRangeText(emoji, start, end, "end");
      composeTextarea.focus();
    };

    emojiToggle.addEventListener("click", () => {
      setEmojiMenuState(emojiPicker.hidden);
    });

    if (composeEmojiPicker) {
      const applyPickerTheme = () => {
        const dark = document.documentElement.classList.contains("dark-mode");
        composeEmojiPicker.setAttribute("theme", dark ? "dark" : "light");
      };
      applyPickerTheme();

      composeEmojiPicker.addEventListener("emoji-click", (event) => {
        const emoji = event?.detail?.unicode || "";
        insertEmoji(emoji);
        setEmojiMenuState(false);
      });
      themeButton?.addEventListener("click", applyPickerTheme);
    }

    document.addEventListener("click", (event) => {
      if (emojiPicker.hidden) return;
      const target = event.target;
      if (!(target instanceof Element)) return;
      if (!emojiPicker.contains(target) && !emojiToggle.contains(target)) {
        setEmojiMenuState(false);
      }
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !emojiPicker.hidden) {
        setEmojiMenuState(false);
        return;
      }
      if (event.key === "Escape" && composeModal && !composeModal.hidden) {
        setComposeModalState(false);
      }
    });

    setEmojiMenuState(false);
    window.closeEmojiWcPopover = () => setEmojiMenuState(false);
  }

})();
