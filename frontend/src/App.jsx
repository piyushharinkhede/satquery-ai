import { useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertCircle,
  ArrowDownToLine,
  ArrowLeftRight,
  BarChart3,
  Bot,
  Check,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  Clock3,
  Eye,
  FileImage,
  Layers3,
  LoaderCircle,
  Map,
  Maximize2,
  Minus,
  Moon,
  Plus,
  ScanSearch,
  Send,
  ShieldCheck,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  analyzeImage,
  askQuestion,
  compareImages,
  getAnalysis,
  getHealth,
  getHistory,
  getReport,
  imageUrl,
  previewImage,
} from "./api";

const COLORS = {
  building: "#e25b53",
  vegetation: "#3ba660",
  water: "#2782e0",
  road: "#f1ae43",
  barren: "#b59769",
  other: "#9aa4b2",
};

const navItems = [
  { id: "overview", label: "Overview", icon: Map },
  { id: "analyze", label: "Image analysis", icon: ScanSearch },
  { id: "change", label: "Change detection", icon: ArrowLeftRight },
  { id: "analytics", label: "Visual analytics", icon: BarChart3 },
  { id: "history", label: "Analysis history", icon: Clock3 },
];

export default function App() {
  const [health, setHealth] = useState(null);
  const [history, setHistory] = useState([]);
  const [analysis, setAnalysis] = useState(null);
  const [runDetection, setRunDetection] = useState(true);
  const [runSegmentation, setRunSegmentation] = useState(true);
  const [imageFile, setImageFile] = useState(null);
  const [imagePreview, setImagePreview] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [activeNav, setActiveNav] = useState("overview");
  const [toast, setToast] = useState("");
  const [darkMode, setDarkMode] = useState(false);

  const refresh = async () => {
    try {
      const [healthData, historyData] = await Promise.all([getHealth(), getHistory()]);
      setHealth(healthData);
      setHistory(historyData.items || []);
    } catch (requestError) {
      setError(requestError.message);
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  useEffect(() => {
    if (!toast) return undefined;
    const timer = window.setTimeout(() => setToast(""), 3200);
    return () => window.clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    return () => {
      if (imagePreview.startsWith("blob:")) URL.revokeObjectURL(imagePreview);
    };
  }, [imagePreview]);

  const selectFile = async (file) => {
    setError("");
    if (!file) return;
    if (!/\.(jpe?g|png|tiff?)$/i.test(file.name)) {
      setError("Choose a JPG, PNG, or TIFF image.");
      return;
    }
    if (file.size > 25 * 1024 * 1024) {
      setError("The maximum upload size is 25 MB.");
      return;
    }
    setImageFile(file);
    if (/\.tiff?$/i.test(file.name)) {
      setBusy("preview");
      try {
        const previewBlob = await previewImage(file);
        setImagePreview(URL.createObjectURL(previewBlob));
      } catch (requestError) {
        setImagePreview("");
        setError(requestError.message);
      } finally {
        setBusy("");
      }
    } else {
      setImagePreview(URL.createObjectURL(file));
    }
  };

  const runAnalysis = async () => {
    if (!imageFile) return setError("Select an image before starting analysis.");
    setBusy("analysis");
    setError("");
    try {
      const result = await analyzeImage(imageFile, runDetection, runSegmentation);
      setAnalysis(result);
      await refresh();
      setToast("Image analysis completed. Check capability status for unavailable models.");
      document.getElementById("analyze")?.scrollIntoView({ behavior: "smooth" });
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy("");
    }
  };

  const openHistory = async (item) => {
    setBusy("history");
    setError("");
    try {
      const result = await getAnalysis(item.id);
      setAnalysis(result);
      setImageFile(null);
      setImagePreview(imageUrl(item.id));
      document.getElementById("analyze")?.scrollIntoView({ behavior: "smooth" });
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy("");
    }
  };

  const downloadReport = async () => {
    if (!analysis?.id) return;
    setBusy("report");
    setError("");
    try {
      const response = await getReport(analysis.id);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `satquery-${analysis.id.slice(0, 8)}.pdf`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy("");
    }
  };

  const jumpTo = (id) => {
    setActiveNav(id);
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <div className={`app-shell ${darkMode ? "theme-dark" : ""}`}>
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><Map size={19} strokeWidth={2.2} /></div>
          <div><strong>SatQuery<span> AI</span></strong><small>VISION INTELLIGENCE</small></div>
        </div>
        <div className="workspace-switch"><span className="workspace-dot" /> Research workspace <ChevronDown size={14} /></div>
        <div className="nav-caption">WORKSPACE</div>
        <nav className="nav-list" aria-label="Main navigation">
          {navItems.map(({ id, label, icon: Icon }) => (
            <button key={id} className={`nav-item ${activeNav === id ? "active" : ""}`} onClick={() => jumpTo(id)}>
              <Icon size={17} /> <span>{label}</span>
              {id === "history" && history.length > 0 && <span className="nav-count">{history.length}</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="privacy-card">
            <ShieldCheck size={17} />
            <div><b>Private by design</b><span>Images stored locally</span></div>
          </div>
          <div className="project-id">PROJECT <b>SIH26167</b><span>SatQuery AI · v1.0.0</span></div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumb">Workspace <ChevronRight size={14} /> <b>Satellite analysis</b></div>
          <div className="topbar-right">
            <div className={`api-status ${health?.status === "ok" ? "online" : "offline"}`}><span /> API {health?.status === "ok" ? "Connected" : "Unavailable"}</div>
            <button className="theme-toggle" onClick={() => setDarkMode((value) => !value)} aria-label={`Switch to ${darkMode ? "light" : "dark"} theme`} title={`Switch to ${darkMode ? "light" : "dark"} theme`}><Moon size={15} /></button>
            <div className="avatar">SQ</div>
          </div>
        </header>

        <div className="page-wrap" id="overview">
          <section className="page-heading">
            <div>
              <div className="eyebrow"><span className="eyebrow-dot" /> SATELLITE INTELLIGENCE PLATFORM</div>
              <h1>Image analysis workspace</h1>
              <p>Explore satellite imagery with model-backed detection, segmentation, and evidence-based answers.</p>
            </div>
            <button className="button button-primary" onClick={() => jumpTo("analyze")}><Plus size={16} /> New analysis</button>
          </section>

          {error && <div className="alert alert-error"><AlertCircle size={17} /><span>{error}</span><button onClick={() => setError("")} aria-label="Dismiss error"><X size={16} /></button></div>}

          <section className="metric-grid" aria-label="Workspace overview">
            <Metric icon={FileImage} label="Analyses run" value={history.length} note="Saved in local history" tone="blue" />
            <Metric icon={ScanSearch} label="Objects detected" value={analysis?.summary?.detection_count ?? "—"} note={analysis?.detection?.available ? "Current image" : "Run an analysis"} tone="green" />
            <Metric icon={Layers3} label="Land-cover classes" value={Object.keys(analysis?.segmentation?.distribution || {}).length || "—"} note={analysis?.segmentation?.available ? "Model classifications" : "Model status dependent"} tone="purple" />
            <Metric icon={Activity} label="Pixel change" value={analysis?.change ? `${analysis.change.change_percentage}%` : "—"} note={analysis?.change ? "Compared image pair" : "Compare two images"} tone="orange" />
          </section>

          <section className="section-block" id="analyze">
            <SectionHeading number="01" title="Image analysis" subtitle="Upload imagery and run available inference models." />
            <div className="analysis-grid">
              <div className="panel upload-panel">
                <PanelTitle icon={Upload} title="Satellite image" subtitle="JPG, PNG, TIFF / GeoTIFF · up to 25 MB" />
                {!imageFile && !analysis ? (
                  <label className="dropzone" onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); selectFile(event.dataTransfer.files[0]); }}>
                    <input type="file" accept=".jpg,.jpeg,.png,.tif,.tiff,image/jpeg,image/png,image/tiff" onChange={(event) => selectFile(event.target.files?.[0])} />
                    <div className="upload-icon"><Upload size={19} /></div>
                    <b>Drop an image here, or <span>browse</span></b>
                    <small>High-resolution imagery is resized for inference.</small>
                  </label>
                ) : (
                  <ImageViewer
                    src={imagePreview || (analysis?.id ? imageUrl(analysis.id) : "")}
                    analysis={analysis}
                    file={imageFile}
                    onReplace={() => { setAnalysis(null); setImageFile(null); setImagePreview(""); }}
                  />
                )}
                {imageFile && !analysis && (
                  <div className="file-selected"><FileImage size={16} /><span>{imageFile.name}</span><small>{formatBytes(imageFile.size)}</small><button onClick={() => { setImageFile(null); setImagePreview(""); }} aria-label="Remove selected file"><X size={15} /></button></div>
                )}
                <div className="viewer-footer">
                  <div className="viewer-legend"><span className="legend-chip"><i className="legend-blue" /> Detection</span><span className="legend-chip"><i className="legend-green" /> Segmentation</span></div>
                  <button className="button button-primary button-small" disabled={!imageFile || !!busy} onClick={runAnalysis}>
                    {busy === "analysis" ? <><LoaderCircle className="spin" size={15} /> Analyzing</> : <><Sparkles size={15} /> Run analysis</>}
                  </button>
                </div>
                <div className="model-options">
                  <label><input type="checkbox" checked={runDetection} onChange={(event) => setRunDetection(event.target.checked)} /> YOLO object detection</label>
                  <label><input type="checkbox" checked={runSegmentation} onChange={(event) => setRunSegmentation(event.target.checked)} /> SegFormer segmentation</label>
                </div>
              </div>

              <div className="panel results-panel">
                <PanelTitle icon={Activity} title="Analysis results" subtitle="Outputs are only shown when inference succeeds." />
                <CapabilityStatus health={health} />
                {analysis ? (
                  <div className="results-content">
                    <div className="result-summary-row">
                      <div><small>DETECTION MODEL OUTPUT</small><b>{analysis.detection?.available ? `${analysis.detection.detections?.length || 0} objects` : "Unavailable"}</b></div>
                      <span className={`status-pill ${analysis.detection?.available ? "success" : "muted"}`}><span />{analysis.detection?.available ? "Complete" : "Unavailable"}</span>
                    </div>
                    {analysis.detection?.available && analysis.detection.detections?.length > 0 ? (
                      <div className="detection-list">{analysis.detection.detections.slice(0, 5).map((item, index) => <div className="detection-row" key={`${item.label}-${index}`}><span className="det-dot" /><b>{item.label}</b><span className="det-conf">{(item.confidence * 100).toFixed(1)}%</span></div>)}
                        {analysis.detection.detections.length > 5 && <small className="muted-text">+ {analysis.detection.detections.length - 5} more detections</small>}</div>
                    ) : <p className="empty-note">{analysis.detection?.error || (analysis.detection?.available ? "No objects detected above the model threshold." : "No object output is available for this image.")}</p>}
                    <div className="result-divider" />
                    <div className="result-summary-row"><div><small>SEMANTIC SEGMENTATION</small><b>{analysis.segmentation?.available ? "Land-cover estimate" : "Unavailable"}</b></div><span className={`status-pill ${analysis.segmentation?.available ? "success" : "muted"}`}><span />{analysis.segmentation?.available ? "Complete" : "Unavailable"}</span></div>
                    {!analysis.segmentation?.available && <p className="empty-note">{analysis.segmentation?.error || "No segmentation output is available for this image."}</p>}
                    <div className="result-actions"><button className="button button-secondary button-small" disabled={!analysis.id || !!busy} onClick={downloadReport}>{busy === "report" ? <LoaderCircle className="spin" size={15} /> : <ArrowDownToLine size={15} />} Download report</button><span className="result-id">ID {analysis.id?.slice(0, 8)}</span></div>
                  </div>
                ) : (
                  <div className="results-empty"><div className="empty-art"><ScanSearch size={25} /></div><b>Your results will appear here</b><span>Upload an image to run analysis and review model outputs.</span></div>
                )}
              </div>
            </div>
          </section>

          <section className="section-block" id="change">
            <SectionHeading number="02" title="Change detection" subtitle="Compare two images with pixel-level differencing." />
            <ChangeDetection currentFile={imageFile} analysisId={analysis?.id} onChange={(change) => {
              setAnalysis((previous) => previous ? { ...previous, change, summary: { ...previous.summary, change_percentage: change.change_percentage } } : previous);
              refresh();
            }} setBusy={setBusy} busy={busy} setError={setError} />
          </section>

          <section className="section-block" id="analytics">
            <SectionHeading number="03" title="Visual analytics" subtitle="Distribution and counts derived from the active model results." />
            <Analytics analysis={analysis} />
          </section>

          <section className="section-block" id="assistant">
            <SectionHeading number="04" title="Ask about this image" subtitle="Answers are grounded in the saved analysis evidence." />
            <Assistant analysis={analysis} />
          </section>

          <section className="section-block" id="history">
            <SectionHeading number="05" title="Analysis history" subtitle="Open a previous image analysis stored in your local database." />
            <History items={history} onOpen={openHistory} busy={busy === "history"} />
          </section>

          <footer className="page-footer"><span>SatQuery AI · SIH26167</span><span>Model outputs may require domain-specific validation before operational use.</span></footer>
        </div>
      </main>
      {toast && <div className="toast"><Check size={16} />{toast}</div>}
    </div>
  );
}

function Metric({ icon: Icon, label, value, note, tone }) {
  return <div className="metric-card"><div className={`metric-icon ${tone}`}><Icon size={17} /></div><div className="metric-copy"><span>{label}</span><b>{value}</b><small>{note}</small></div></div>;
}

function SectionHeading({ number, title, subtitle }) {
  return <div className="section-heading"><span className="section-number">{number}</span><div><h2>{title}</h2><p>{subtitle}</p></div></div>;
}

function PanelTitle({ icon: Icon, title, subtitle }) {
  return <div className="panel-title"><div className="panel-title-icon"><Icon size={16} /></div><div><b>{title}</b><small>{subtitle}</small></div></div>;
}

function CapabilityStatus({ health }) {
  const models = health?.models;
  const labels = [
    ["detection", "Object detector"],
    ["segmentation", "Segmentation model"],
    ["change_detection", "Change analysis"],
  ];
  return <div className="capability-list">{labels.map(([key, label]) => {
    const capability = models?.[key];
    const available = !!capability?.available;
    return <div className="capability-item" key={key}><span className={`cap-dot ${available ? "ready" : "not-ready"}`} /><span>{label}</span><small>{available ? (capability.loaded === false ? "Ready to load" : "Available") : "Unavailable"}</small></div>;
  })}</div>;
}

function ImageViewer({ src, analysis, file, onReplace }) {
  const [zoom, setZoom] = useState(1);
  const [showMask, setShowMask] = useState(false);
  const [showBoxes, setShowBoxes] = useState(true);
  const [opacity, setOpacity] = useState(58);
  const [offset, setOffset] = useState({ x: 0, y: 0 });
  const drag = useRef(null);
  const metadata = analysis?.metadata;
  const dimensions = metadata?.processed_width && metadata?.processed_height
    ? `${metadata.processed_width} / ${metadata.processed_height}`
    : "4 / 3";
  const maskSrc = analysis?.segmentation?.mask_base64
    ? `data:image/png;base64,${analysis.segmentation.mask_base64}`
    : "";
  const hasMask = !!analysis?.segmentation?.available && !!maskSrc;
  const detections = analysis?.detection?.available ? analysis.detection.detections || [] : [];

  const imageRatio = metadata?.processed_width && metadata?.processed_height
    ? metadata.processed_width / metadata.processed_height
    : 4 / 3;
  return (
    <div className="viewer-shell">
      <div className="viewer-toolbar">
        <span className="viewer-file"><FileImage size={14} />{file?.name || analysis?.filename || "Stored image"}</span>
        <div className="viewer-tools">
          {hasMask && <button className={`icon-button ${showMask ? "selected" : ""}`} title="Toggle segmentation mask" onClick={() => setShowMask((value) => !value)}><Layers3 size={15} /></button>}
          {detections.length > 0 && <button className={`icon-button ${showBoxes ? "selected" : ""}`} title="Toggle detection boxes" onClick={() => setShowBoxes((value) => !value)}><Eye size={15} /></button>}
          {file && <button className="icon-button" title="Choose another image" onClick={onReplace}><X size={15} /></button>}
        </div>
      </div>
      <div className="viewer-canvas" onPointerDown={(event) => { if (zoom > 1) { event.currentTarget.setPointerCapture(event.pointerId); drag.current = { x: event.clientX - offset.x, y: event.clientY - offset.y }; } }} onPointerMove={(event) => { if (drag.current) setOffset({ x: event.clientX - drag.current.x, y: event.clientY - drag.current.y }); }} onPointerUp={() => { drag.current = null; }}>
        {src ? <div className="image-stage" style={{ aspectRatio: dimensions, width: `min(100%, ${Math.min(720, Math.round(430 * imageRatio))}px)`, transform: `translate(${offset.x}px, ${offset.y}px) scale(${zoom})` }}>
          <img className="stage-image" src={src} alt="Uploaded satellite imagery" />
          {showMask && hasMask && <img className="stage-overlay" style={{ opacity: opacity / 100 }} src={maskSrc} alt="Semantic segmentation overlay" />}
          {showBoxes && detections.map((detection, index) => {
            const [x1, y1, x2, y2] = detection.box;
            const width = metadata?.processed_width || metadata?.width || 1;
            const height = metadata?.processed_height || metadata?.height || 1;
            return <div className="detection-box" key={`${detection.label}-${index}`} style={{ left: `${x1 / width * 100}%`, top: `${y1 / height * 100}%`, width: `${(x2 - x1) / width * 100}%`, height: `${(y2 - y1) / height * 100}%` }}><span>{detection.label} {(detection.confidence * 100).toFixed(0)}%</span></div>;
          })}
        </div> : <div className="viewer-placeholder"><Map size={30} /><span>Image preview will appear here</span></div>}
        {showMask && hasMask && <div className="mask-opacity"><span>Mask opacity</span><input aria-label="Mask opacity" type="range" min="15" max="90" value={opacity} onChange={(event) => setOpacity(Number(event.target.value))} /></div>}
        {src && <div className="zoom-controls"><button className="icon-button" aria-label="Zoom out" onClick={() => setZoom((value) => Math.max(0.65, value - 0.2))}><Minus size={14} /></button><span>{Math.round(zoom * 100)}%</span><button className="icon-button" aria-label="Zoom in" onClick={() => setZoom((value) => Math.min(3, value + 0.2))}><Plus size={14} /></button><button className="icon-button" aria-label="Reset zoom" onClick={() => { setZoom(1); setOffset({ x: 0, y: 0 }); }}><Maximize2 size={14} /></button></div>}
      </div>
      <div className="metadata-strip">
        <span><b>SIZE</b>{metadata ? `${metadata.width} × ${metadata.height}` : file ? formatBytes(file.size) : "—"}</span>
        <span><b>FORMAT</b>{metadata?.format || file?.name.split(".").pop()?.toUpperCase() || "—"}</span>
        {metadata?.crs && <span><b>CRS</b>{metadata.crs}</span>}
        {!metadata?.crs && <span><b>GEOREF</b>{metadata ? "Not present" : "—"}</span>}
      </div>
    </div>
  );
}

function ChangeDetection({ currentFile, analysisId, onChange, setBusy, busy, setError }) {
  const [before, setBefore] = useState(null);
  const [after, setAfter] = useState(null);
  const [result, setResult] = useState(null);
  const [includeSemantic, setIncludeSemantic] = useState(false);
  const [beforeUrl, setBeforeUrl] = useState("");
  const [afterUrl, setAfterUrl] = useState("");

  useEffect(() => {
    let active = true;
    let objectUrl = "";
    if (currentFile) {
      setBefore(currentFile);
      objectUrl = URL.createObjectURL(currentFile);
      setBeforeUrl(objectUrl);
    } else if (analysisId) {
      setBefore(null);
      setBeforeUrl("");
      fetch(imageUrl(analysisId))
        .then((response) => {
          if (!response.ok) throw new Error("Could not load the saved comparison image.");
          return response.blob();
        })
        .then((blob) => {
          if (!active) return;
          const file = new File([blob], "saved-analysis.png", { type: "image/png" });
          objectUrl = URL.createObjectURL(blob);
          setBefore(file);
          setBeforeUrl(objectUrl);
        })
        .catch((requestError) => { if (active) setError(requestError.message); });
    } else {
      setBefore(null);
      setBeforeUrl("");
    }
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [currentFile, analysisId, setError]);

  const run = async () => {
    if (!before || !after) {
      setError("Choose both the earlier and later image to compare.");
      return;
    }
    setBusy("change");
    setError("");
    try {
      const response = await compareImages(before, after, analysisId, includeSemantic);
      setResult(response);
      onChange(response);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy("");
    }
  };

  return <div className="panel change-panel">
    <div className="change-inputs">
      <ChangeInput title="Earlier image" image={before} url={beforeUrl} onSelect={(file) => { setBefore(file); setBeforeUrl(URL.createObjectURL(file)); }} />
      <div className="compare-arrow"><ArrowLeftRight size={19} /></div>
      <ChangeInput title="Later image" image={after} url={afterUrl} onSelect={(file) => { setAfter(file); setAfterUrl(URL.createObjectURL(file)); }} />
    </div>
    <div className="change-footer"><div className="change-options"><div className="method-note"><CircleHelp size={15} /><span>Pixel differencing requires co-registered, radiometrically comparable imagery.</span></div><label><input type="checkbox" checked={includeSemantic} onChange={(event) => setIncludeSemantic(event.target.checked)} /> Also compare SegFormer land-cover estimates</label></div><button className="button button-primary button-small" onClick={run} disabled={!before || !after || !!busy}>{busy === "change" ? <><LoaderCircle className="spin" size={15} /> Comparing</> : <><ArrowLeftRight size={15} /> Compare images</>}</button></div>
    {result && <div className="change-result">
      <div className="change-stat"><span>PIXELS MARKED AS CHANGED</span><b>{result.change_percentage}%</b><small>{result.changed_pixels.toLocaleString()} / {result.total_pixels.toLocaleString()} pixels · threshold {result.threshold}/255</small></div>
      <div className="change-images">{beforeUrl && <div><small>EARLIER IMAGE</small><img src={beforeUrl} alt="Earlier satellite image" /></div>}{result.overlay_base64 && <div><small>DIFFERENCE OVERLAY · RED = CHANGED</small><img src={`data:image/png;base64,${result.overlay_base64}`} alt="Pixel difference overlay" /></div>}</div>
      {result.semantic_change?.available && <div className="semantic-changes"><b>Estimated category-area changes</b>{result.semantic_change.category_changes.length ? result.semantic_change.category_changes.map((item) => <span key={item.category}>{capitalize(item.category)} <strong>{item.change_percentage_points > 0 ? "+" : ""}{item.change_percentage_points} pp</strong></span>) : <small>No mapped category area changed between these model outputs.</small>}<small>{result.semantic_change.warning}</small></div>}
      {result.semantic_change && !result.semantic_change.available && <p className="warning-note"><AlertCircle size={14} />Semantic comparison unavailable: {result.semantic_change.error}</p>}
      <p className="warning-note"><AlertCircle size={14} />{result.warning}</p>
    </div>}
  </div>;
}

function ChangeInput({ title, image, url, onSelect }) {
  return <label className="change-input">
    <div className="change-input-head"><b>{title}</b><span>{image ? image.name : "Required"}</span></div>
    {url ? <img className="change-preview" src={url} alt={`${title} preview`} /> : <div className="change-empty"><Upload size={19} /><span>Select an image</span></div>}
    <input type="file" accept=".jpg,.jpeg,.png,.tif,.tiff,image/jpeg,image/png,image/tiff" onChange={(event) => { const selected = event.target.files?.[0]; if (selected) onSelect(selected); }} />
    <span className="change-browse">{image ? "Replace image" : "Browse files"}</span>
  </label>;
}

function Analytics({ analysis }) {
  const distribution = analysis?.segmentation?.available ? analysis.segmentation.distribution || {} : {};
  const landData = Object.entries(distribution).map(([name, value]) => ({ name, value: value.percentage, confidence: value.mean_confidence, color: COLORS[name] || COLORS.other }));
  const detectionData = Object.entries(analysis?.detection?.counts || {}).map(([name, count]) => ({ name, count }));
  const hasAny = landData.length > 0 || detectionData.length > 0;
  return <div className="analytics-grid">
    <div className="panel chart-panel"><PanelTitle icon={Layers3} title="Land-cover distribution" subtitle="Share of image pixels per mapped category." />
      {landData.length ? <><div className="chart-area"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={landData} dataKey="value" nameKey="name" innerRadius={62} outerRadius={89} paddingAngle={2} stroke="none">{landData.map((item) => <Cell key={item.name} fill={item.color} />)}</Pie><Tooltip formatter={(value) => [`${value}%`, "Area"]} /></PieChart></ResponsiveContainer><div className="donut-label"><b>{landData.length}</b><span>classes</span></div></div><div className="legend-grid">{landData.map((item) => <div key={item.name}><i style={{ backgroundColor: item.color }} /><span>{capitalize(item.name)}</span><b>{item.value}%</b></div>)}</div></> : <ChartEmpty available={analysis?.segmentation?.available} label="Land-cover chart" />}
    </div>
    <div className="panel chart-panel"><PanelTitle icon={ScanSearch} title="Detected objects" subtitle="Count by detector label." />
      {detectionData.length ? <div className="bar-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={detectionData} layout="vertical" margin={{ left: 2, right: 16, top: 6, bottom: 4 }}><CartesianGrid stroke="#edf0f4" horizontal={false} /><XAxis type="number" allowDecimals={false} axisLine={false} tickLine={false} tick={{ fontSize: 11, fill: "#8290a1" }} /><YAxis type="category" dataKey="name" axisLine={false} tickLine={false} width={76} tick={{ fontSize: 11, fill: "#647184" }} /><Tooltip /><Bar dataKey="count" fill="#4186d8" radius={[0, 5, 5, 0]} barSize={17} /></BarChart></ResponsiveContainer></div> : <ChartEmpty available={analysis?.detection?.available} label="Detection chart" />}
    </div>
    {!hasAny && <div className="analytics-footnote"><CircleHelp size={14} />Charts appear after the corresponding model returns usable output. No sample values are displayed.</div>}
  </div>;
}

function ChartEmpty({ available, label }) {
  return <div className="chart-empty"><div><BarChart3 size={22} /></div><b>{label} {available ? "has no data" : "unavailable"}</b><span>{available ? "The model returned no categories for this image." : "Run analysis with the model available to generate this chart."}</span></div>;
}

function Assistant({ analysis }) {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const suggestions = ["What objects are visible?", "How much vegetation is present?", "What changed between images?"];

  useEffect(() => {
    setMessages([]);
  }, [analysis?.id]);

  const send = async (value = question) => {
    const prompt = value.trim();
    if (!prompt) return;
    if (!analysis?.id) {
      setMessages((items) => [...items, { role: "user", text: prompt }, { role: "assistant", text: "Run an image analysis first so I can answer from its evidence.", available: false }]);
      setQuestion("");
      return;
    }
    setMessages((items) => [...items, { role: "user", text: prompt }]);
    setQuestion("");
    setLoading(true);
    try {
      const response = await askQuestion(analysis.id, prompt);
      setMessages((items) => [...items, { role: "assistant", text: response.answer, evidence: response.evidence, available: response.available }]);
    } catch (error) {
      setMessages((items) => [...items, { role: "assistant", text: error.message, available: false }]);
    } finally {
      setLoading(false);
    }
  };

  return <div className="panel assistant-panel">
    <div className="assistant-intro"><div className="assistant-avatar"><Bot size={18} /></div><div><b>SatQuery assistant</b><span>Answers only from computed analysis evidence</span></div><span className="grounded-badge"><ShieldCheck size={13} /> Evidence grounded</span></div>
    <div className="chat-log" aria-live="polite">
      {messages.length === 0 && <div className="chat-welcome"><div className="sparkle-box"><Sparkles size={20} /></div><b>Ask a question about your imagery</b><p>I can summarize detector results, land-cover estimates, and pixel-change statistics when they are available.</p><div className="suggestion-list">{suggestions.map((item) => <button key={item} onClick={() => send(item)}>{item}<ChevronRight size={14} /></button>)}</div></div>}
      {messages.map((message, index) => <div className={`chat-message ${message.role}`} key={`${index}-${message.text.slice(0, 8)}`}><div className="message-avatar">{message.role === "assistant" ? <Bot size={15} /> : "Y"}</div><div className="message-body"><span className="message-role">{message.role === "assistant" ? "SATQUERY AI" : "YOU"}</span><p>{message.text}</p>{message.evidence && <div className="evidence-chip"><Check size={12} /> Source: {message.evidence.source.replaceAll("_", " ")}</div>}</div></div>)}
      {loading && <div className="chat-message assistant"><div className="message-avatar"><Bot size={15} /></div><div className="typing"><i /><i /><i /></div></div>}
    </div>
    <form className="chat-input-row" onSubmit={(event) => { event.preventDefault(); send(); }}><input value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Ask a question about this image..." maxLength={1000} /><button type="submit" disabled={!question.trim() || loading} aria-label="Send question"><Send size={16} /></button></form>
    <div className="assistant-disclaimer"><ShieldCheck size={13} /> Answers reflect the selected model's output and are not independently verified.</div>
  </div>;
}

function History({ items, onOpen, busy }) {
  if (!items.length) return <div className="panel history-empty"><Clock3 size={23} /><b>No saved analyses yet</b><span>Completed analyses appear here.</span></div>;
  return <div className="panel history-panel"><div className="history-head"><span>IMAGE</span><span>ANALYSIS</span><span>DATE</span><span /></div>
    {items.map((item) => <button className="history-row" key={item.id} onClick={() => onOpen(item)} disabled={busy}>
      <span className="history-file"><div><FileImage size={16} /></div><b>{item.filename}</b></span>
      <span className="history-summary">{item.summary?.detection_count ?? 0} detections · {item.summary?.dominant_land_cover ? capitalize(item.summary.dominant_land_cover) : "Land cover unavailable"}</span>
      <span className="history-date">{new Date(item.created_at).toLocaleString()}</span>
      <span className="history-open">{busy ? <LoaderCircle className="spin" size={15} /> : <ChevronRight size={17} />}</span>
    </button>)}
  </div>;
}

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB"];
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  return `${(bytes / 1024 ** index).toFixed(index ? 1 : 0)} ${units[index]}`;
}

function capitalize(value) {
  return value.charAt(0).toUpperCase() + value.slice(1);
}
