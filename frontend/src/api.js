const API_URL =
  import.meta.env.VITE_API_URL ||
  (import.meta.env.DEV ? "http://localhost:8000" : "");

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_URL}${path}`, options);
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error(
        `Cannot reach the SatQuery API at ${API_URL}. Start the backend with: uvicorn app.main:app --app-dir backend --reload`,
      );
    }
    throw error;
  }
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      message = body.detail || message;
    } catch {
      // Keep the HTTP status message when the server does not return JSON.
    }
    throw new Error(message);
  }
  return response;
}

export async function getHealth() {
  return (await request("/api/health")).json();
}

export async function getHistory() {
  return (await request("/api/history")).json();
}

export async function analyzeImage(file, runDetection, runSegmentation) {
  const form = new FormData();
  form.append("file", file);
  form.append("run_detection", String(runDetection));
  form.append("run_segmentation", String(runSegmentation));
  return (await request("/api/analyze", { method: "POST", body: form })).json();
}

export async function previewImage(file) {
  const form = new FormData();
  form.append("file", file);
  return (await request("/api/preview", { method: "POST", body: form })).blob();
}

export async function compareImages(before, after, analysisId, includeSemantic) {
  const form = new FormData();
  form.append("before", before);
  form.append("after", after);
  if (analysisId) form.append("analysis_id", analysisId);
  form.append("include_semantic", String(includeSemantic));
  return (await request("/api/change-detection", { method: "POST", body: form })).json();
}

export async function getAnalysis(id) {
  return (await request(`/api/analysis/${id}`)).json();
}

export async function askQuestion(analysisId, question) {
  return (
    await request("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ analysis_id: analysisId, question }),
    })
  ).json();
}

export async function getReport(id) {
  return request(`/api/report/${id}`);
}

export function imageUrl(id) {
  return `${API_URL}/api/image/${id}`;
}
