import axios from "axios";

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem("aktp_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401 && !err.config?.url?.includes("/api/auth/login")) {
      sessionStorage.removeItem("aktp_token");
      sessionStorage.removeItem("aktp_user");
    }
    return Promise.reject(err);
  }
);

export function resolveAssetUrl(path) {
  if (!path) return "/ak-tuition-logo.png";
  if (path.startsWith("http://") || path.startsWith("https://") || path.startsWith("data:")) return path;
  if (path === "/assets/ak-tuition-logo.png") return "/ak-tuition-logo.png";
  return `${API_BASE_URL}${path}`;
}

async function rethrowBlobApiError(err, fallback = "Unable to open document.") {
  if (err?.response?.data instanceof Blob) {
    try {
      const txt = await err.response.data.text();
      const parsed = JSON.parse(txt);
      if (parsed?.detail) {
        err.parsedMessage = parsed.detail;
        throw err;
      }
    } catch (inner) {
      if (inner === err) throw err;
    }
  }
  err.parsedMessage = err?.response?.data?.detail || fallback;
  throw err;
}

export async function downloadAuthorizedFile(url, filename) {
  try {
    const response = await api.get(url, { responseType: "blob" });
    const mime = response.headers?.["content-type"] || (filename.toLowerCase().endsWith(".pdf") ? "application/pdf" : "application/octet-stream");
    const blobUrl = window.URL.createObjectURL(new Blob([response.data], { type: mime }));
    const link = document.createElement("a");
    link.href = blobUrl;
    link.setAttribute("download", filename);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(blobUrl);
  } catch (err) {
    await rethrowBlobApiError(err, "Download failed.");
  }
}

export async function openAuthorizedPdf(url, filename = "AK_Document.pdf") {
  try {
    const response = await api.get(url, { responseType: "blob" });
    const blobUrl = window.URL.createObjectURL(new Blob([response.data], { type: "application/pdf" }));
    window.dispatchEvent(new CustomEvent("aktp-open-pdf", { detail: { blobUrl, filename, title: filename, isImage: false } }));
  } catch (err) {
    await rethrowBlobApiError(err, "Could not open PDF document.");
  }
}

export function openAssetViewer(dataOrUrl, filename = "AK_Document") {
  const resolved = resolveAssetUrl(dataOrUrl);
  const lower = resolved.toLowerCase();
  const isImage = lower.startsWith("data:image/") || /\.(png|jpe?g|webp|gif)(\?|$)/.test(lower);
  window.dispatchEvent(new CustomEvent("aktp-open-pdf", { detail: { blobUrl: resolved, filename, title: filename, isImage } }));
}

export default api;
