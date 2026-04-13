(function () {
  const overlay = document.getElementById("pixelModalOverlay");
  const modal = document.getElementById("pixelModal");
  const canvas = document.getElementById("pixelCanvas");
  const colorInput = document.getElementById("pixelColor");
  const closeBtn = document.getElementById("pixelClose");
  const clearBtn = document.getElementById("pixelClear");
  const eraserBtn = document.getElementById("pixelEraser");
  const saveBtn = document.getElementById("pixelSave");
  const openAvatarEditor = document.getElementById("openAvatarEditor");
  const openComposePixelEditor = document.getElementById("openComposePixelEditor");

  if (!overlay || !modal || !canvas || !colorInput || !closeBtn || !clearBtn || !eraserBtn || !saveBtn) {
    return;
  }

  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const GRID = 8;
  const CELL = canvas.width / GRID;
  let eraserMode = false;
  let isDrawing = false;
  let target = "compose";

  const pixels = Array.from({ length: GRID * GRID }, () => "#ffffff");

  const render = () => {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    for (let y = 0; y < GRID; y += 1) {
      for (let x = 0; x < GRID; x += 1) {
        ctx.fillStyle = pixels[y * GRID + x];
        ctx.fillRect(x * CELL, y * CELL, CELL, CELL);
        ctx.strokeStyle = "#d0d6e6";
        ctx.strokeRect(x * CELL, y * CELL, CELL, CELL);
      }
    }
  };

  const setCell = (x, y) => {
    if (x < 0 || x >= GRID || y < 0 || y >= GRID) return;
    pixels[y * GRID + x] = eraserMode ? "#ffffff" : colorInput.value;
    render();
  };

  const getCell = (event) => {
    const rect = canvas.getBoundingClientRect();
    const px = (event.clientX - rect.left) * (canvas.width / rect.width);
    const py = (event.clientY - rect.top) * (canvas.height / rect.height);
    return {
      x: Math.floor(px / CELL),
      y: Math.floor(py / CELL),
    };
  };

  const resetCanvas = () => {
    pixels.fill("#ffffff");
    render();
  };

  const closeModal = () => {
    modal.hidden = true;
    overlay.hidden = true;
  };

  const openModal = (nextTarget) => {
    target = nextTarget;
    modal.hidden = false;
    overlay.hidden = false;
  };

  canvas.addEventListener("pointerdown", (event) => {
    isDrawing = true;
    const cell = getCell(event);
    setCell(cell.x, cell.y);
  });
  canvas.addEventListener("pointermove", (event) => {
    if (!isDrawing) return;
    const cell = getCell(event);
    setCell(cell.x, cell.y);
  });
  canvas.addEventListener("pointerup", () => {
    isDrawing = false;
  });
  canvas.addEventListener("pointerleave", () => {
    isDrawing = false;
  });

  clearBtn.addEventListener("click", resetCanvas);
  eraserBtn.addEventListener("click", () => {
    eraserMode = !eraserMode;
    eraserBtn.textContent = eraserMode ? "Кисть" : "Ластик";
  });
  closeBtn.addEventListener("click", closeModal);
  overlay.addEventListener("click", closeModal);

  saveBtn.addEventListener("click", async () => {
    const exportCanvas = document.createElement("canvas");
    exportCanvas.width = GRID;
    exportCanvas.height = GRID;
    const exportCtx = exportCanvas.getContext("2d");
    if (!exportCtx) return;
    for (let y = 0; y < GRID; y += 1) {
      for (let x = 0; x < GRID; x += 1) {
        exportCtx.fillStyle = pixels[y * GRID + x];
        exportCtx.fillRect(x, y, 1, 1);
      }
    }

    const blob = await new Promise((resolve) => exportCanvas.toBlob(resolve, "image/png"));
    if (!blob) return;
    const file = new File([blob], "pixel-art.png", { type: "image/png" });

    if (target === "avatar") {
      const formData = new FormData();
      formData.append("avatar", file, "avatar.png");
      const response = await fetch("/profile/avatar", {
        method: "POST",
        body: formData,
      });
      if (!response.ok) {
        alert("Не удалось сохранить аватар. Проверьте, что изображение 8x8 PNG.");
        return;
      }
      closeModal();
      window.location.reload();
      return;
    }

    const inputs = Array.from(document.querySelectorAll('input[name^="gallery_file_"]'));
    if (!inputs.length) {
      closeModal();
      return;
    }
    const firstEmpty = inputs.find((input) => !input.files || input.files.length === 0) || inputs[0];
    const dt = new DataTransfer();
    dt.items.add(file);
    firstEmpty.files = dt.files;
    closeModal();
  });

  openAvatarEditor?.addEventListener("click", () => openModal("avatar"));
  openComposePixelEditor?.addEventListener("click", () => openModal("compose"));

  window.openPixelEditor = function openPixelEditor(options) {
    openModal(options?.target === "avatar" ? "avatar" : "compose");
  };

  resetCanvas();
})();
