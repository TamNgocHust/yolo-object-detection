import { useEffect, useState } from "react";
import {
  API_BASE_URL,
  checkHealth,
  detectImage,
  detectVideo,
} from "./services/api";
import "./App.css";

const MAX_UPLOAD_MB = 20;
const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024;
const IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"];
const IMAGE_EXTS = [".jpg", ".jpeg", ".png", ".webp"];

function hasExtension(filename, extensions) {
  const lower = (filename || "").toLowerCase();
  return extensions.some((ext) => lower.endsWith(ext));
}

function App() {
  const [backendStatus, setBackendStatus] = useState("checking");
  const [mode, setMode] = useState("image");
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [confidence, setConfidence] = useState(0.25);

  const [imageResult, setImageResult] = useState(null);
  const [videoResult, setVideoResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    checkHealth()
      .then(() => setBackendStatus("online"))
      .catch(() => setBackendStatus("offline"));
  }, []);

  useEffect(() => {
    return () => {
      if (preview) URL.revokeObjectURL(preview);
    };
  }, [preview]);

  function handleModeChange(nextMode) {
    if (nextMode === mode || loading) return;
    setMode(nextMode);
    setFile(null);
    setPreview("");
    setImageResult(null);
    setVideoResult(null);
    setError("");
  }

  function handleFileChange(event) {
    const selectedFile = event.target.files?.[0];
    setImageResult(null);
    setVideoResult(null);
    setError("");

    if (!selectedFile) {
      setFile(null);
      setPreview("");
      return;
    }

    const isValid =
      mode === "image"
        ? IMAGE_TYPES.includes(selectedFile.type) ||
          hasExtension(selectedFile.name, IMAGE_EXTS)
        : selectedFile.type === "video/mp4" ||
          hasExtension(selectedFile.name, [".mp4"]);

    if (!isValid) {
      setError(
        mode === "image"
          ? "Vui lòng chọn ảnh định dạng JPG, PNG hoặc WEBP."
          : "Vui lòng chọn video định dạng MP4."
      );
      setFile(null);
      setPreview("");
      return;
    }

    if (selectedFile.size > MAX_UPLOAD_BYTES) {
      setError(`Dung lượng file không được vượt quá ${MAX_UPLOAD_MB} MB.`);
      setFile(null);
      setPreview("");
      return;
    }

    setFile(selectedFile);
    setPreview(URL.createObjectURL(selectedFile));
  }

  async function handleDetect() {
    if (!file) {
      setError(
        mode === "image"
          ? "Vui lòng chọn ảnh trước."
          : "Vui lòng chọn video MP4 trước."
      );
      return;
    }

    setLoading(true);
    setError("");
    setImageResult(null);
    setVideoResult(null);

    try {
      if (mode === "image") {
        const data = await detectImage(file, confidence);
        setImageResult(data);
      } else {
        const data = await detectVideo(file, confidence);
        setVideoResult(data);
      }
    } catch (err) {
      setError(err.message || "Có lỗi xảy ra khi xử lý.");
    } finally {
      setLoading(false);
    }
  }

  async function handleDownloadVideo() {
    if (!videoResult?.video_url) return;
    setDownloading(true);
    setError("");

    try {
      const url = `${API_BASE_URL}${videoResult.video_url}`;
      const response = await fetch(url);
      if (!response.ok) {
        throw new Error(`Không tải được video (HTTP ${response.status}).`);
      }
      const blob = await response.blob();
      const blobUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = blobUrl;
      link.download = `detected_${videoResult.filename || "video.mp4"}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
    } catch (err) {
      setError(err.message || "Tải video thất bại.");
    } finally {
      setDownloading(false);
    }
  }

  const videoStats = Object.entries(
    videoResult?.total_detections_per_class || {}
  );

  return (
    <main className="container">
      <header className="header">
        <h1>YOLO Object Detection</h1>
        <p>Phát hiện đối tượng trên ảnh và video bằng YOLOv8n</p>
        <div className={`status ${backendStatus}`}>
          Backend: {backendStatus}
        </div>
      </header>

      <section className="panel">
        <div className="tabs">
          <button
            type="button"
            className={mode === "image" ? "tab active" : "tab"}
            onClick={() => handleModeChange("image")}
            disabled={loading}
          >
            Nhận diện Ảnh
          </button>
          <button
            type="button"
            className={mode === "video" ? "tab active" : "tab"}
            onClick={() => handleModeChange("video")}
            disabled={loading}
          >
            Nhận diện Video
          </button>
        </div>

        <label className="upload-label">
          {mode === "image"
            ? `Chọn ảnh (JPG, PNG, WEBP — tối đa ${MAX_UPLOAD_MB} MB)`
            : `Chọn video (MP4, tối đa 10 giây và ${MAX_UPLOAD_MB} MB)`}
          <input
            key={mode}
            type="file"
            accept={
              mode === "image"
                ? "image/jpeg,image/png,image/webp"
                : "video/mp4,.mp4"
            }
            onChange={handleFileChange}
          />
        </label>

        <div className="confidence">
          <label>Ngưỡng confidence: {confidence.toFixed(2)}</label>
          <input
            type="range"
            min="0.05"
            max="0.95"
            step="0.05"
            value={confidence}
            onChange={(e) => setConfidence(Number(e.target.value))}
          />
        </div>

        {preview && (
          <div className="preview">
            <h3>{mode === "image" ? "Ảnh gốc" : "Video gốc"}</h3>
            {mode === "image" ? (
              <img src={preview} alt="Original upload" />
            ) : (
              <video src={preview} controls />
            )}
          </div>
        )}

        <button
          type="button"
          className="primary-btn"
          onClick={handleDetect}
          disabled={!file || loading}
        >
          {loading
            ? mode === "image"
              ? "Đang nhận diện ảnh..."
              : "Đang xử lý video (có thể mất vài chục giây)..."
            : mode === "image"
            ? "Detect Objects"
            : "Detect Video"}
        </button>

        {error && <p className="error">{error}</p>}
      </section>

      {imageResult && (
        <section className="panel">
          <h2>Kết quả phát hiện ảnh</h2>

          <div className="statistics">
            <div>
              <strong>{imageResult.total_objects}</strong>
              <span>Tổng số đối tượng</span>
            </div>
            <div>
              <strong>{imageResult.processing_time}s</strong>
              <span>Thời gian xử lý</span>
            </div>
            <div>
              <strong>{imageResult.confidence_threshold.toFixed(2)}</strong>
              <span>Ngưỡng confidence</span>
            </div>
          </div>

          <div className="result-media">
            <h3>Ảnh đã gắn bounding box</h3>
            <img
              src={`data:image/jpeg;base64,${imageResult.annotated_image}`}
              alt="YOLO detection result"
            />
          </div>

          <h3>Danh sách đối tượng</h3>
          {imageResult.detections.length === 0 ? (
            <p>Không phát hiện đối tượng nào ở ngưỡng này.</p>
          ) : (
            <div className="table-wrapper">
              <table>
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Class</th>
                    <th>Confidence</th>
                    <th>Bounding Box (x1, y1, x2, y2)</th>
                  </tr>
                </thead>
                <tbody>
                  {imageResult.detections.map((item, index) => (
                    <tr key={index}>
                      <td>{index + 1}</td>
                      <td>{item.class_name}</td>
                      <td>{(item.confidence * 100).toFixed(2)}%</td>
                      <td>{item.bbox.join(", ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {videoResult && (
        <section className="panel">
          <h2>Kết quả phát hiện video</h2>

          <div className="statistics">
            <div>
              <strong>{videoResult.frames_processed}</strong>
              <span>Số frame đã xử lý</span>
            </div>
            <div>
              <strong>{videoResult.duration_sec}s</strong>
              <span>Thời lượng video</span>
            </div>
            <div>
              <strong>{videoResult.processing_time}s</strong>
              <span>Thời gian xử lý (CPU)</span>
            </div>
            <div>
              <strong>{videoResult.resolution}</strong>
              <span>Độ phân giải</span>
            </div>
          </div>

          <div className="result-media">
            <h3>Video kết quả</h3>
            <video
              src={`${API_BASE_URL}${videoResult.video_url}`}
              controls
            />
            <p className="hint">
              Lưu ý: Video được mã hóa bằng codec <code>mp4v</code> của OpenCV;
              nếu trình duyệt Chrome/Edge hiện màn hình đen, hãy bấm nút tải bên
              dưới rồi mở bằng Media Player hoặc VLC.
            </p>
            <button
              type="button"
              className="secondary-btn"
              onClick={handleDownloadVideo}
              disabled={downloading}
            >
              {downloading ? "Đang tải..." : "Tải video kết quả (.mp4)"}
            </button>
          </div>

          <h3>Thống kê theo lớp đối tượng</h3>
          {videoStats.length === 0 ? (
            <p>Không phát hiện đối tượng nào trong video.</p>
          ) : (
            <div className="table-wrapper">
              <table>
                <thead>
                  <tr>
                    <th>Class</th>
                    <th>Tổng lượt phát hiện (cộng dồn frame)</th>
                    <th>Tối đa trong 1 frame</th>
                  </tr>
                </thead>
                <tbody>
                  {videoStats.map(([label, totalCount]) => (
                    <tr key={label}>
                      <td>{label}</td>
                      <td>{totalCount}</td>
                      <td>{videoResult.max_per_frame?.[label] ?? 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </main>
  );
}

export default App;