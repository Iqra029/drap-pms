// Send the label photo to the server and fill the form with what was read
const button = document.getElementById("readLabel");
button.addEventListener("click", async () => {
  const file = document.getElementById("labelImage").files[0];
  const status = document.getElementById("ocrStatus");
  if (!file) { status.textContent = "Choose a picture first."; return; }

  const data = new FormData();
  data.append("image", file);
  status.textContent = "Reading... the first time can take a few minutes.";
  button.disabled = true;
  try {
    const response = await fetch(button.dataset.url, {
      method: "POST",
      headers: { "X-CSRFToken": document.getElementById("csrf").value },
      body: data,
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    let count = 0;
    for (const [name, value] of Object.entries(result.fields)) {
      if (value) { document.getElementById(name).value = value; count++; }
    }
    status.textContent = count + " field(s) filled. Please check them against the pack.";
  } catch (error) {
    status.textContent = error.message || "Could not read the label.";
  } finally {
    button.disabled = false;
  }
});
