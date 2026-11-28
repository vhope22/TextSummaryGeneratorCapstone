(() => {
  "use strict";

  const MAX_BYTES = 1_048_576;
  const MIN_CHARS = 20;
  const fileInput = document.getElementById("file-input");
  const fileDetails = document.getElementById("file-details");
  const dropzone = document.getElementById("dropzone");
  const pasteForm = document.getElementById("paste-form");
  const pasteInput = document.getElementById("paste-input");
  const submitButton = document.getElementById("submit-button");
  const status = document.getElementById("status");
  const originalPanel = document.getElementById("original");
  const summaryPanel = document.getElementById("summary");
  const statsPanel = document.getElementById("stats");
  const copyButton = document.getElementById("copy-summary");
  const resetButton = document.getElementById("start-over");

  function setStatus(message, kind = "") {
    status.textContent = message;
    status.dataset.kind = kind;
  }

  function formatSize(bytes) {
    return bytes < 1024 ? `${bytes} B` : `${(bytes / 1024).toFixed(1)} KB`;
  }

  function clearResults() {
    originalPanel.textContent = "";
    summaryPanel.textContent = "";
    statsPanel.textContent = "";
    copyButton.disabled = true;
  }

  function checkFile(file) {
    if (!file.name.toLowerCase().endsWith(".txt")) {
      throw new Error("Only .txt files are allowed.");
    }
    if (file.size > MAX_BYTES) {
      throw new Error("This file is larger than 1 MB. Choose a smaller .txt file.");
    }
  }

  async function submitFile(file) {
    try {
      checkFile(file);
      fileInput.value = "";
      pasteInput.value = "";
      fileDetails.textContent = `${file.name} · ${formatSize(file.size)}`;
      clearResults();
      const form = new FormData();
      form.append("file", file, file.name);
      await sendRequest(form);
    } catch (error) {
      setStatus(error.message || "This file could not be read as plain text.", "error");
    }
  }

  async function submitText(event) {
    event.preventDefault();
    const text = pasteInput.value;
    if (!text.trim()) {
      setStatus("Add some text to summarize.", "error");
      pasteInput.focus();
      return;
    }
    if (text.trim().length < MIN_CHARS) {
      setStatus("Enter at least 20 characters so there is enough text to summarize.", "error");
      pasteInput.focus();
      return;
    }
    if (new Blob([text]).size > MAX_BYTES) {
      setStatus("This input is larger than 1 MB. Paste less text.", "error");
      pasteInput.focus();
      return;
    }
    fileInput.value = "";
    fileDetails.textContent = "No file selected.";
    clearResults();
    const form = new FormData();
    form.append("text", text);
    await sendRequest(form);
  }

  async function sendRequest(body) {
    const wasDisabled = submitButton.disabled;
    const resetWasDisabled = resetButton.disabled;
    submitButton.disabled = true;
    resetButton.disabled = true;
    fileInput.disabled = true;
    pasteInput.disabled = true;
    setStatus("Summarizing…", "working");
    try {
      const response = await fetch("/api/summarize", {
        method: "POST",
        headers: body instanceof FormData ? undefined : { "Content-Type": "application/json" },
        body,
        credentials: "same-origin",
      });
      const payload = await response.json().catch(() => null);
      if (!response.ok) {
        throw new Error(payload?.error?.message || "Something went wrong while summarizing. Try again.");
      }
      originalPanel.textContent = payload.original;
      summaryPanel.textContent = payload.summary;
      const stats = payload.stats || {};
      statsPanel.textContent = `${stats.original_words ?? 0} words → ${stats.summary_words ?? 0} words · ${stats.reduction_percent ?? 0}% reduction`;
      summaryPanel.scrollTop = 0;
      copyButton.disabled = false;
      setStatus("Summary ready.", "success");
    } catch (error) {
      setStatus(error.message || "Something went wrong while summarizing. Try again.", "error");
    } finally {
      submitButton.disabled = wasDisabled;
      resetButton.disabled = resetWasDisabled;
      fileInput.disabled = false;
      pasteInput.disabled = false;
    }
  }

  fileInput.addEventListener("change", () => {
    if (fileInput.files.length > 1) {
      fileInput.value = "";
      setStatus("Please add one .txt file at a time.", "error");
      return;
    }
    if (fileInput.files[0]) submitFile(fileInput.files[0]);
  });

  pasteForm.addEventListener("submit", submitText);

  ["dragenter", "dragover"].forEach((eventName) => {
    dropzone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropzone.classList.add("is-dragover");
    });
  });
  ["dragleave", "drop"].forEach((eventName) => {
    dropzone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropzone.classList.remove("is-dragover");
    });
  });
  dropzone.addEventListener("drop", (event) => {
    const files = Array.from(event.dataTransfer?.files || []);
    if (files.length !== 1) {
      setStatus("Please add one .txt file at a time.", "error");
      return;
    }
    submitFile(files[0]);
  });

  copyButton.addEventListener("click", async () => {
    if (!summaryPanel.textContent) return;
    try {
      await navigator.clipboard.writeText(summaryPanel.textContent);
      setStatus("Copied.", "success");
    } catch (_error) {
      setStatus("Could not copy automatically. Select the summary and copy it.", "error");
    }
  });

  resetButton.addEventListener("click", () => {
    fileInput.value = "";
    fileDetails.textContent = "No file selected.";
    pasteInput.value = "";
    clearResults();
    setStatus("");
    pasteInput.focus();
  });
})();
