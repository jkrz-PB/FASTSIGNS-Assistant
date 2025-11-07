const ingestForm = document.getElementById("ingest-form");
const ingestStatus = document.getElementById("ingest-status");
const chatForm = document.getElementById("chat-form");
const responseBox = document.getElementById("chat-response");

const setStatus = (element, message, isError = false) => {
  element.textContent = message;
  element.style.color = isError ? "#b00020" : "#0a7b28";
};

ingestForm?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const fileInput = document.getElementById("file");
  if (!fileInput.files.length) {
    setStatus(ingestStatus, "Please choose a file to upload.", true);
    return;
  }
  const formData = new FormData();
  formData.append("file", fileInput.files[0]);
  setStatus(ingestStatus, "Uploading…");
  try {
    const res = await fetch("/api/ingest", {
      method: "POST",
      body: formData,
    });
    if (!res.ok) {
      const error = await res.json();
      throw new Error(error.detail || "Upload failed");
    }
    const data = await res.json();
    setStatus(ingestStatus, `Stored ${data.chunks_added} chunks.`);
    ingestForm.reset();
  } catch (error) {
    console.error(error);
    setStatus(ingestStatus, error.message || "Upload failed", true);
  }
});

chatForm?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const textarea = document.getElementById("question");
  const question = textarea.value.trim();
  if (!question) {
    responseBox.textContent = "Please enter a question.";
    return;
  }
  responseBox.textContent = "Thinking…";
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    if (!res.ok) {
      const error = await res.json();
      throw new Error(error.detail || "Chat failed");
    }
    const data = await res.json();
    const sources = (data.contexts || [])
      .map((ctx, idx) => {
        const score = typeof ctx.score === "number" ? ctx.score.toFixed(3) : "n/a";
        return `Source ${idx + 1} (${ctx.source}): score ${score}`;
      })
      .join("\n");
    responseBox.textContent = sources
      ? `${data.answer}\n\n${sources}`
      : data.answer;
  } catch (error) {
    console.error(error);
    responseBox.textContent = error.message || "Chat failed.";
  }
});
