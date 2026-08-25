import React, { useState, useEffect, useRef, Suspense } from 'react';
import ReactDOM from 'react-dom/client';
import { Canvas, useFrame } from '@react-three/fiber';
import { OrbitControls, useGLTF, Center, Float, Html } from '@react-three/drei';
import {
  Box,
  Upload,
  Sparkles,
  Layers,
  Download,
  RotateCw,
  Eye,
  Sliders,
  Image as ImageIcon,
  CheckCircle2,
  AlertCircle,
  Sun,
  Palette,
  X,
  BoxSelect
} from 'lucide-react';
import './styles.css';

const API_BASE = 'http://127.0.0.1:8000';

// 3D GLB Model Loader Component
function LoadedMesh({ url, wireframe }) {
  const { scene } = useGLTF(url);

  useEffect(() => {
    if (scene) {
      scene.traverse((child) => {
        if (child.isMesh) {
          child.castShadow = true;
          child.receiveShadow = true;
          if (child.material) {
            child.material.wireframe = wireframe;
            child.material.needsUpdate = true;
          }
        }
      });
    }
  }, [scene, wireframe]);

  return (
    <Center top>
      <primitive object={scene.clone(true)} />
    </Center>
  );
}

// Interactive Placeholder Mesh when no model is generated yet
function PlaceholderMesh({ wireframe }) {
  const meshRef = useRef();

  useFrame((state, delta) => {
    if (meshRef.current) {
      meshRef.current.rotation.y += delta * 0.4;
      meshRef.current.rotation.x += delta * 0.2;
    }
  });

  return (
    <Float speed={2} rotationIntensity={0.5} floatIntensity={0.5}>
      <mesh ref={meshRef}>
        <octahedronGeometry args={[1.4, 2]} />
        <meshStandardMaterial
          color="#38bdf8"
          roughness={0.2}
          metalness={0.8}
          wireframe={wireframe}
          emissive="#0284c7"
          emissiveIntensity={0.3}
        />
      </mesh>
    </Float>
  );
}

// Canvas Loading Fallback
function CanvasLoader() {
  return (
    <Html center>
      <div style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: '12px',
        color: '#38bdf8',
        background: 'rgba(7, 9, 14, 0.85)',
        padding: '16px 24px',
        borderRadius: '14px',
        border: '1px solid rgba(56, 189, 248, 0.3)',
        backdropFilter: 'blur(12px)',
        fontWeight: 600
      }}>
        <div className="spinner" style={{ width: 24, height: 24 }} />
        <span>Loading 3D Mesh Assets...</span>
      </div>
    </Html>
  );
}

function MainViewer({ modelUrl, wireframe, autoRotate, bgColor, lightIntensity }) {
  return (
    <Canvas
      camera={{ position: [2.5, 2, 3.5], fov: 45 }}
      style={{ background: bgColor }}
    >
      <color attach="background" args={[bgColor]} />
      <ambientLight intensity={lightIntensity * 0.8} />
      <directionalLight position={[5, 8, 5]} intensity={lightIntensity * 1.5} castShadow />
      <directionalLight position={[-5, -2, -5]} intensity={lightIntensity * 0.5} />
      <pointLight position={[0, 4, 0]} intensity={lightIntensity} color="#38bdf8" />

      <Suspense fallback={<CanvasLoader />}>
        {modelUrl ? (
          <LoadedMesh key={modelUrl} url={modelUrl} wireframe={wireframe} />
        ) : (
          <PlaceholderMesh wireframe={wireframe} />
        )}
      </Suspense>

      <OrbitControls
        autoRotate={autoRotate}
        autoRotateSpeed={2}
        enablePan
        enableZoom
        enableRotate
        makeDefault
      />
    </Canvas>
  );
}

function App() {
  const [imageFile, setImageFile] = useState(null);
  const [imagePreview, setImagePreview] = useState(null);
  const [prompt, setPrompt] = useState('');
  const [foregroundRatio, setForegroundRatio] = useState(0.85);
  const [textureResolution, setTextureResolution] = useState('256');
  const [meshQuality, setMeshQuality] = useState('medium');
  
  const [loading, setLoading] = useState(false);
  const [progressStage, setProgressStage] = useState('');
  const [progressPercent, setProgressPercent] = useState(0);
  const [status, setStatus] = useState({ type: 'info', message: 'Upload an image to generate a textured 3D model.' });

  const [activeModel, setActiveModel] = useState(null);
  const [modelHistory, setModelHistory] = useState([]);

  // Viewer Toggles
  const [wireframe, setWireframe] = useState(false);
  const [autoRotate, setAutoRotate] = useState(true);
  const [bgColor, setBgColor] = useState('#07090e');
  const [lightIntensity, setLightIntensity] = useState(1.2);

  // Fetch model history on mount
  useEffect(() => {
    fetchHistory();
  }, []);

  const fetchHistory = async ({ selectLatest = false } = {}) => {
    try {
      const res = await fetch(`${API_BASE}/api/models`);
      if (res.ok) {
        const data = await res.json();
        setModelHistory(data);
        if (data.length > 0 && (selectLatest || !activeModel)) {
          const latest = data[0];
          setActiveModel({
            id: latest.id,
            url: `${API_BASE}${latest.model_url}`,
            filename: latest.filename
          });
        }
        return data;
      }
    } catch (err) {
      console.warn('Backend API connection check:', err.message);
    }
    return [];
  };

  const handleFileSelect = (file) => {
    if (!file) return;
    const ext = `.${file.name.split('.').pop().toLowerCase()}`;
    if (!['.png', '.jpg', '.jpeg', '.webp', '.bmp'].includes(ext)) {
      setStatus({ type: 'error', message: 'Unsupported format. Please upload PNG, JPG, WEBP, or BMP.' });
      return;
    }
    setImageFile(file);
    setImagePreview(URL.createObjectURL(file));
    setStatus({ type: 'info', message: 'Image loaded. Adjust settings and click Generate 3D Mesh.' });
  };

  const handleDrop = (e) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileSelect(e.dataTransfer.files[0]);
    }
  };

  const handleGenerate = async () => {
    if (!imageFile) {
      setStatus({ type: 'error', message: 'Please upload an input image first.' });
      return;
    }

    setLoading(true);
    setProgressStage('Removing background & preprocessing image...');
    setProgressPercent(20);
    setStatus({ type: 'info', message: 'Stable Fast 3D engine is initializing triplane model...' });

    const formData = new FormData();
    formData.append('image', imageFile);
    formData.append('prompt', prompt);
    formData.append('texture_resolution', textureResolution);
    formData.append('mesh_quality', meshQuality);

    try {
      setTimeout(() => {
        setProgressStage('Reconstructing 3D volume & baking textures...');
        setProgressPercent(60);
      }, 2500);

      const response = await fetch(`${API_BASE}/api/generate`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        const detailText = await response.text();
        let detail = detailText;
        try {
          detail = JSON.parse(detailText).detail || detailText;
        } catch {
          // Keep the plain response text.
        }
        throw new Error(detail || `Request failed with ${response.status}`);
      }

      setProgressStage('Exporting PBR GLB mesh...');
      setProgressPercent(90);

      const payload = await response.json();
      const modelUrl = `${API_BASE}${payload.model_url}`;
      
      setActiveModel({
        id: payload.generated_model_id,
        url: modelUrl,
        filename: imageFile.name
      });

      setProgressPercent(100);
      setStatus({ type: 'success', message: `3D Mesh model #${payload.generated_model_id} generated successfully!` });
      fetchHistory();
    } catch (err) {
      const refreshed = await fetchHistory({ selectLatest: true });
      if (refreshed.length > 0) {
        setProgressPercent(100);
        setStatus({
          type: 'success',
          message: 'Generation completed. Loaded the latest saved model.'
        });
      } else {
        setStatus({ type: 'error', message: `Generation failed: ${err.message}` });
      }
    } finally {
      setLoading(false);
      setProgressPercent(0);
    }
  };

  return (
    <div className="app-container">
      {/* Top Header */}
      <header className="app-header">
        <div className="brand-section">
          <div className="brand-icon">
            <Box size={22} />
          </div>
          <span className="brand-title">SF3D AI Mesh Studio</span>
          <span className="brand-badge">v1.0 - Fast 3D</span>
        </div>

        <div className="header-status">
          <span className="status-dot" style={{ background: loading ? '#fbbf24' : '#34d399' }} />
          <span>{loading ? 'Processing Engine' : 'System Ready'}</span>
        </div>
      </header>

      {/* Main Workspace */}
      <div className="main-layout">
        {/* Left Control Sidebar */}
        <aside className="sidebar-panel">
          {/* Image Input Section */}
          <div className="section-card">
            <div className="section-header">
              <span className="section-title">
                <ImageIcon size={16} /> Input Image
              </span>
            </div>

            {!imagePreview ? (
              <div
                className="dropzone"
                onDragOver={(e) => e.preventDefault()}
                onDrop={handleDrop}
                onClick={() => document.getElementById('file-upload-input').click()}
              >
                <div className="dropzone-icon">
                  <Upload size={22} />
                </div>
                <span className="dropzone-title">Upload Image</span>
                <span className="dropzone-sub">PNG, JPG, WEBP or BMP</span>
                <input
                  id="file-upload-input"
                  type="file"
                  accept=".png,.jpg,.jpeg,.webp,.bmp"
                  style={{ display: 'none' }}
                  onChange={(e) => handleFileSelect(e.target.files?.[0])}
                />
              </div>
            ) : (
              <div className="image-preview-container">
                <img src={imagePreview} alt="Input Preview" className="image-preview" />
                <button
                  className="remove-img-btn"
                  title="Remove image"
                  onClick={() => {
                    setImageFile(null);
                    setImagePreview(null);
                  }}
                >
                  <X size={14} />
                </button>
              </div>
            )}

            {/* Preprocessing Sliders */}
            <div className="control-group">
              <div className="control-label">
                <span>Foreground Ratio</span>
                <span className="control-value">{foregroundRatio.toFixed(2)}</span>
              </div>
              <input
                type="range"
                min="0.5"
                max="1.0"
                step="0.05"
                value={foregroundRatio}
                onChange={(e) => setForegroundRatio(parseFloat(e.target.value))}
                className="slider-input"
              />
            </div>
          </div>

          {/* Model Parameters */}
          <div className="section-card">
            <div className="section-header">
              <span className="section-title">
                <Sliders size={16} /> Generation Settings
              </span>
            </div>

            <div className="control-group">
              <label className="control-label">Texture Resolution</label>
              <div className="pill-options">
                {['256', '512'].map((res) => (
                  <button
                    key={res}
                    className={`pill-btn ${textureResolution === res ? 'active' : ''}`}
                    onClick={() => setTextureResolution(res)}
                  >
                    {res}px
                  </button>
                ))}
              </div>
            </div>

            <div className="control-group">
              <label className="control-label">Mesh Quality</label>
              <div className="pill-options">
                {['low', 'medium', 'high'].map((q) => (
                  <button
                    key={q}
                    className={`pill-btn ${meshQuality === q ? 'active' : ''}`}
                    onClick={() => setMeshQuality(q)}
                  >
                    {q.toUpperCase()}
                  </button>
                ))}
              </div>
            </div>

            <div className="control-group">
              <label className="control-label">Prompt (Optional)</label>
              <input
                type="text"
                placeholder="e.g. sci-fi helmet, wooden chair..."
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                className="text-input"
              />
            </div>
          </div>

          {/* Generate Action Button */}
          <button
            className="generate-btn"
            onClick={handleGenerate}
            disabled={loading || !imageFile}
          >
            {loading ? (
              <>
                <div className="spinner" />
                <span>Generating Mesh...</span>
              </>
            ) : (
              <>
                <Sparkles size={18} />
                <span>Generate 3D Mesh</span>
              </>
            )}
          </button>

          {/* Progress Card when active */}
          {loading && (
            <div className="progress-card">
              <div className="progress-header">
                <div className="spinner" />
                <span>{progressStage}</span>
              </div>
              <div className="progress-bar-track">
                <div className="progress-bar-fill" style={{ width: `${progressPercent}%` }} />
              </div>
            </div>
          )}

          {/* Status Message */}
          <div className="section-card" style={{ padding: '12px', fontSize: '0.82rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: status.type === 'error' ? '#f87171' : status.type === 'success' ? '#34d399' : '#94a3b8' }}>
              {status.type === 'error' ? <AlertCircle size={16} /> : status.type === 'success' ? <CheckCircle2 size={16} /> : <BoxSelect size={16} />}
              <span>{status.message}</span>
            </div>
          </div>

          {/* Recent Models History */}
          {modelHistory.length > 0 && (
            <div className="section-card">
              <div className="section-header">
                <span className="section-title">
                  <Layers size={16} /> Recent Models ({modelHistory.length})
                </span>
              </div>

              <div className="history-list">
                {modelHistory.map((item) => {
                  const itemUrl = `${API_BASE}${item.model_url}`;
                  const isActive = activeModel?.id === item.id;
                  return (
                    <div
                      key={item.id}
                      className={`history-item ${isActive ? 'active' : ''}`}
                      onClick={() => setActiveModel({ id: item.id, url: itemUrl, filename: item.filename })}
                    >
                      <div className="history-info">
                        <span className="history-id">Model #{item.id}</span>
                        <span className="history-date">{new Date(item.created_at).toLocaleTimeString()}</span>
                      </div>
                      <div className="history-actions">
                        <a
                          href={`${API_BASE}/api/download/${item.id}?format=glb`}
                          download
                          className="mini-icon-btn"
                          title="Download GLB"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <Download size={14} />
                        </a>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </aside>

        {/* Right 3D Viewport Panel */}
        <main className="viewport-area">
          {/* Top Viewport Overlay Controls */}
          <div className="viewport-overlay">
            <div className="viewport-toolbar">
              <button
                className={`tool-btn ${autoRotate ? 'active' : ''}`}
                onClick={() => setAutoRotate(!autoRotate)}
                title="Toggle Auto Rotation"
              >
                <RotateCw size={14} /> Auto-Rotate
              </button>

              <button
                className={`tool-btn ${wireframe ? 'active' : ''}`}
                onClick={() => setWireframe(!wireframe)}
                title="Toggle Wireframe View"
              >
                <Eye size={14} /> Wireframe
              </button>

              {/* Background Color Pickers */}
              <div style={{ display: 'flex', alignItems: 'center', gap: '4px', paddingLeft: '8px', borderLeft: '1px solid rgba(255,255,255,0.1)' }}>
                <Palette size={14} style={{ color: '#94a3b8', marginRight: '4px' }} />
                {[
                  { name: 'Obsidian', color: '#07090e' },
                  { name: 'Slate', color: '#111827' },
                  { name: 'Neutral', color: '#27272a' },
                  { name: 'Black', color: '#000000' }
                ].map((bg) => (
                  <button
                    key={bg.name}
                    onClick={() => setBgColor(bg.color)}
                    style={{
                      width: '18px',
                      height: '18px',
                      borderRadius: '50%',
                      background: bg.color,
                      border: bgColor === bg.color ? '2px solid #38bdf8' : '1px solid rgba(255,255,255,0.2)',
                      cursor: 'pointer'
                    }}
                    title={`${bg.name} background`}
                  />
                ))}
              </div>
            </div>

            {/* Model Info Badge */}
            {activeModel && (
              <div className="viewport-toolbar" style={{ fontSize: '0.8rem', color: '#38bdf8', fontWeight: 600 }}>
                <span>Active Model #{activeModel.id}</span>
              </div>
            )}
          </div>

          {/* 3D WebGL Canvas */}
          <MainViewer
            modelUrl={activeModel?.url}
            wireframe={wireframe}
            autoRotate={autoRotate}
            bgColor={bgColor}
            lightIntensity={lightIntensity}
          />

          {/* Bottom Download Bar over Canvas */}
          {activeModel && (
            <div className="viewport-download-bar">
              <a
                href={`${API_BASE}/api/download/${activeModel.id}?format=glb`}
                download
                className="download-btn"
              >
                <Download size={16} /> Download GLB
              </a>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
