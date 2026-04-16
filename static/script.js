const form = document.getElementById("generate-form");
const queryInput = document.getElementById("query");
const schemaInput = document.getElementById("schema");
const generateBtn = document.getElementById("generate-btn");
const copyBtn = document.getElementById("copy-btn");
const statusEl = document.getElementById("status");
const sqlOutput = document.getElementById("sql-output");
const explanationOutput = document.getElementById("explanation-output");

function setStatus(message, type = "") {
  statusEl.textContent = message;
  statusEl.classList.remove("error", "ok");
  if (type) statusEl.classList.add(type);
}

function resetOutput() {
  sqlOutput.textContent = "Your SQL will appear here.";
  explanationOutput.textContent = "A simple explanation will appear here.";
  copyBtn.disabled = true;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const query = queryInput.value.trim();
  const schema = schemaInput.value.trim();

  if (!query) {
    setStatus("Please enter a query before generating SQL.", "error");
    resetOutput();
    return;
  }

  generateBtn.disabled = true;
  setStatus("Generating SQL...", "");

  try {
    const response = await fetch("/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, schema }),
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.error || "Something went wrong.");
    }

    sqlOutput.textContent = data.sql;
    explanationOutput.textContent = data.explanation;
    copyBtn.disabled = false;
    setStatus("SQL generated successfully.", "ok");
  } catch (error) {
    const fallback = "Failed to generate SQL right now. Please try again.";
    setStatus(error.message || fallback, "error");
    resetOutput();
  } finally {
    generateBtn.disabled = false;
  }
});

copyBtn.addEventListener("click", async () => {
  const sql = sqlOutput.textContent.trim();
  if (!sql || sql === "Your SQL will appear here.") return;

  try {
    await navigator.clipboard.writeText(sql);
    setStatus("SQL copied to clipboard.", "ok");
  } catch {
    setStatus("Could not copy automatically. Please copy manually.", "error");
  }
});
