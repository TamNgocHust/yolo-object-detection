const RAW_BASE_URL = import.meta.env.VITE_API_BASE_URL;

// Dùng !== undefined thay vì || để giữ nguyên chuỗi rỗng "" khi chạy sau Nginx (Giai đoạn 4)
export const API_BASE_URL =
  RAW_BASE_URL !== undefined
    ? RAW_BASE_URL.replace(/\/$/, "")
    : "http://localhost:8000";

async function parseResponse(response, fallbackError) {
  const data = await response.json().catch(() => null);

  if (!response.ok) {
    throw new Error(data?.detail || `${fallbackError} (HTTP ${response.status})`);
  }

  if (!data) {
    throw new Error("Server trả về dữ liệu không hợp lệ.");
  }

  return data;
}

export async function checkHealth() {
  const response = await fetch(`${API_BASE_URL}/health`);
  return parseResponse(response, "Backend không khả dụng");
}

export async function detectImage(file, confidence) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("confidence", confidence);

  // Không tự đặt Content-Type; trình duyệt sẽ tự gắn boundary cho multipart/form-data
  const response = await fetch(`${API_BASE_URL}/api/detect/image`, {
    method: "POST",
    body: formData,
  });

  return parseResponse(response, "Phát hiện ảnh thất bại");
}

export async function detectVideo(file, confidence) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("confidence", confidence);

  const response = await fetch(`${API_BASE_URL}/api/detect/video`, {
    method: "POST",
    body: formData,
  });

  return parseResponse(response, "Phát hiện video thất bại");
}