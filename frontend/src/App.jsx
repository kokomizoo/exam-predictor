import React, { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { 
  BookOpen, 
  UploadCloud, 
  FileText, 
  CheckCircle2, 
  AlertCircle, 
  Loader2, 
  Sparkles, 
  RotateCcw, 
  Download, 
  Copy, 
  Check, 
  Trash2,
  ChevronDown,
  ChevronUp,
  FileCheck,
  Compass,
  Moon,
  Sun
} from 'lucide-react';

const API_BASE = '/api';

export default function App() {
  // Theme state
  const [isDark, setIsDark] = useState(() => {
    const saved = localStorage.getItem('theme');
    if (saved) return saved === 'dark';
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
  });

  useEffect(() => {
    if (isDark) {
      document.documentElement.classList.add('dark');
      localStorage.setItem('theme', 'dark');
    } else {
      document.documentElement.classList.remove('dark');
      localStorage.setItem('theme', 'light');
    }
  }, [isDark]);

  // Input parameters
  const [course, setCourse] = useState('Algorithms Design and Analysis (11313)');
  const [examType, setExamType] = useState('midterm');
  const [mode, setMode] = useState('A'); // A, B, C
  const [years, setYears] = useState(5);
  const [wipeFirst, setWipeFirst] = useState(true);

  // Dual Files state
  const [examFiles, setExamFiles] = useState([]);
  const [materialFiles, setMaterialFiles] = useState([]);
  const [isDraggingExams, setIsDraggingExams] = useState(false);
  const [isDraggingMaterials, setIsDraggingMaterials] = useState(false);
  const [isUploadingExams, setIsUploadingExams] = useState(false);
  const [isUploadingMaterials, setIsUploadingMaterials] = useState(false);
  const [examSuccessMsg, setExamSuccessMsg] = useState('');
  const [materialSuccessMsg, setMaterialSuccessMsg] = useState('');
  const [inventory, setInventory] = useState({ past_papers_count: 0, course_materials_count: 0 });

  // Execution state
  const [isLoading, setIsLoading] = useState(false);
  const [loadingStep, setLoadingStep] = useState(0);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [copied, setCopied] = useState(false);
  const [studyRedirecting, setStudyRedirecting] = useState(false);
  const [expandedArchetype, setExpandedArchetype] = useState(0);
  const [activeTab, setActiveTab] = useState('report'); // 'report' | 'archetypes' | 'delta'

  const examInputRef = useRef(null);
  const materialInputRef = useRef(null);

  // Fetch initial workspace inventory
  const fetchInventory = async () => {
    try {
      const res = await fetch(`${API_BASE}/inventory`);
      if (res.ok) {
        const data = await res.json();
        setInventory(data);
      }
    } catch {
      // API might be warming up
    }
  };

  useEffect(() => {
    fetchInventory();
  }, []);

  // Loading step simulation
  useEffect(() => {
    let interval;
    if (isLoading) {
      setLoadingStep(0);
      const steps = [
        "Connecting to PSUT Archive & clearing stale workspace...",
        "Downloading assets & running PyMuPDF / RapidOCR...",
        "Generating dense vector embeddings (FastEmbed bge-small)...",
        "Forming similarity graph & detecting Louvain communities...",
        "Synthesizing syllabus alignment delta & probability model..."
      ];
      let current = 0;
      interval = setInterval(() => {
        current = (current + 1) % steps.length;
        setLoadingStep(current);
      }, 3500);
    }
    return () => clearInterval(interval);
  }, [isLoading]);

  // Upload Handlers for Dual Dropzones
  const handleUploadExams = async (files) => {
    if (!files || files.length === 0) return;
    const fileList = Array.from(files);
    setExamFiles((prev) => [...prev, ...fileList]);
    setIsUploadingExams(true);
    setExamSuccessMsg('');

    try {
      const fd = new FormData();
      fileList.forEach((f) => fd.append('files', f));
      const res = await fetch(`${API_BASE}/upload/past-papers`, {
        method: 'POST',
        body: fd
      });
      if (res.ok) {
        const data = await res.json();
        setExamSuccessMsg(`✓ ${data.uploaded_count} exam(s) buffered to ./past_papers`);
        setTimeout(() => setExamSuccessMsg(''), 4000);
        fetchInventory();
      }
    } catch (err) {
      console.error('Failed to upload past exams:', err);
    } finally {
      setIsUploadingExams(false);
    }
  };

  const handleUploadMaterials = async (files) => {
    if (!files || files.length === 0) return;
    const fileList = Array.from(files);
    setMaterialFiles((prev) => [...prev, ...fileList]);
    setIsUploadingMaterials(true);
    setMaterialSuccessMsg('');

    try {
      const fd = new FormData();
      fileList.forEach((f) => fd.append('files', f));
      const res = await fetch(`${API_BASE}/upload/course-materials`, {
        method: 'POST',
        body: fd
      });
      if (res.ok) {
        const data = await res.json();
        setMaterialSuccessMsg(`✓ ${data.uploaded_count} file(s) buffered to ./course_materials`);
        setTimeout(() => setMaterialSuccessMsg(''), 4000);
        fetchInventory();
      }
    } catch (err) {
      console.error('Failed to upload course materials:', err);
    } finally {
      setIsUploadingMaterials(false);
    }
  };

  // Run Prediction Pipeline
  const handleRun = async () => {
    if (!course.trim()) {
      setError("Please specify a course name or 5-digit code.");
      return;
    }

    setError(null);
    setIsLoading(true);
    setResult(null);

    try {
      // 1. Wipe old workspace if checked
      if (wipeFirst) {
        await fetch(`${API_BASE}/wipe`, { method: 'POST' });
        // Re-buffer any local files staged in this session
        if (examFiles.length > 0) {
          const fd = new FormData();
          examFiles.forEach((f) => fd.append('files', f));
          await fetch(`${API_BASE}/upload/past-papers`, { method: 'POST', body: fd });
        }
        if (materialFiles.length > 0) {
          const fd = new FormData();
          materialFiles.forEach((f) => fd.append('files', f));
          await fetch(`${API_BASE}/upload/course-materials`, { method: 'POST', body: fd });
        }
      }

      // 2. Trigger prediction pipeline
      const response = await fetch(`${API_BASE}/predict`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          course: course.trim(),
          exam_type: examType,
          mode: mode,
          years: years,
          fetch_materials: true,
          wipe_first: false // already handled above
        })
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: 'Prediction failed.' }));
        throw new Error(errorData.detail || 'Server encountered an error during prediction.');
      }

      const data = await response.json();
      setResult(data);
      fetchInventory();
    } catch (err) {
      setError(err.message || "An unexpected error occurred.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleCopy = async () => {
    const text = result?.markdown_content || result?.report_markdown || result?.report || result?.markdown || '';
    if (!text) return;
    let ok = false;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
        ok = true;
      } else {
        throw new Error('Clipboard API unavailable');
      }
    } catch {
      try {
        const textarea = document.createElement('textarea');
        textarea.value = text;
        textarea.style.position = 'fixed';
        textarea.style.left = '-9999px';
        textarea.style.top = '0';
        document.body.appendChild(textarea);
        textarea.focus();
        textarea.select();
        ok = document.execCommand('copy');
        document.body.removeChild(textarea);
      } catch (err) {
        console.error('Copy failed:', err);
      }
    }
    if (ok) {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const handleDownload = () => {
    const text = result?.markdown_content || result?.report_markdown || result?.report || result?.markdown || '';
    if (!text) return;
    const blob = new Blob([text], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `prediction_${(result?.course_name || course).replace(/\s+/g, '_').toLowerCase()}_${result?.target_exam || examType}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleStartScientificStudy = async () => {
    const markdownText = result?.markdown_content || result?.report_markdown || result?.report || result?.markdown || '';
    const payload = `SYSTEM INSTRUCTIONS FOR NOTEBOOKLM: 
You are an expert academic tutor preparing me for my upcoming university exam. I am pasting in the highest-probability exam topics generated by my prediction engine. 

Please execute the following study plan:
Phase 1: Generate a highly concentrated, exam-friendly summary of ONLY these predicted topics. Break down complex algorithms or formulas into simple, retainable concepts.
Phase 2: Transition into Active Recall testing. Ask me difficult, midterm-level questions based on these topics one by one. 
Rule: Force me to answer before you provide the solution. If my answer is wrong, use the Feynman technique to point out the specific gap in my logic.

--- PREDICTION DATA ---
${markdownText}`;

    let copySuccessful = false;

    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(payload);
        copySuccessful = true;
      } else {
        throw new Error('Clipboard API unavailable in this context');
      }
    } catch {
      try {
        const textarea = document.createElement('textarea');
        textarea.value = payload;
        textarea.style.position = 'fixed';
        textarea.style.left = '-9999px';
        textarea.style.top = '0';
        document.body.appendChild(textarea);
        textarea.focus();
        textarea.select();
        copySuccessful = document.execCommand('copy');
        document.body.removeChild(textarea);
      } catch (fallbackErr) {
        console.error('Fallback copy failed:', fallbackErr);
      }
    }

    if (copySuccessful) {
      setStudyRedirecting(true);
      window.open('https://notebooklm.google.com/', '_blank');
      setTimeout(() => {
        setStudyRedirecting(false);
      }, 2500);
    }
  };

  const quickPicks = [
    { label: 'Algorithms (11313)', query: 'Algorithms Design and Analysis (11313)' },
    { label: 'AI (14330)', query: 'Artificial Intelligence (14330)' },
    { label: 'Database Systems (11323)', query: 'Database Systems (11323)' },
  ];

  return (
    <div className={`min-h-screen bg-[var(--bg-page)] text-[var(--text-primary)] selection:bg-[#446954]/20 selection:text-[#446954] transition-colors duration-200 ${isDark ? 'dark' : ''}`}>
      {/* Top Quiet Navigation */}
      <header className="border-b border-[var(--border-subtle)] bg-[var(--bg-page)]/80 backdrop-blur-sm sticky top-0 z-30 transition-colors">
        <div className="max-w-4xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className="w-8 h-8 rounded-full bg-[#3a5546]/10 dark:bg-[#446954]/25 text-[#3a5546] dark:text-[#7ee787] flex items-center justify-center font-serif font-bold text-sm shadow-xs transition-colors">
              Ψ
            </div>
            <div>
              <h1 className="text-base font-semibold tracking-tight text-[var(--text-primary)] m-0">Exam Predictor</h1>
              <p className="text-xs text-[var(--text-muted)] m-0">Syllabus Alignment & Archetype Engine</p>
            </div>
          </div>

          <div className="flex items-center space-x-3 text-xs text-[var(--text-secondary)]">
            <div className="hidden sm:flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-[var(--bg-subtle)] border border-[var(--border-subtle)]">
              <span className="w-1.5 h-1.5 rounded-full bg-[#34a853] animate-pulse"></span>
              <span>FastEmbed & Louvain Ready</span>
            </div>

            {/* Dark Mode Toggle */}
            <button
              onClick={() => setIsDark(!isDark)}
              className="p-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-hover)] cursor-pointer transition-colors shadow-2xs"
              title={isDark ? "Switch to light mode" : "Switch to dark mode"}
              aria-label="Toggle theme"
            >
              {isDark ? (
                <Sun className="w-4 h-4 text-[#fbbf24]" />
              ) : (
                <Moon className="w-4 h-4 text-[#4b5563]" />
              )}
            </button>

            {result && (
              <button
                onClick={() => setResult(null)}
                className="flex items-center space-x-1 text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer transition-colors px-2 py-1"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                <span>New Run</span>
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="max-w-4xl mx-auto px-6 py-10">
        {!result && (
          <div className="space-y-8 animate-in fade-in duration-500">
            {/* Introductory Header */}
            <div className="text-center max-w-xl mx-auto pt-4 pb-2">
              <h2 className="text-3xl font-serif font-normal text-[var(--text-primary)] tracking-tight">
                Exam Archetype & Recurrence Modeling
              </h2>
              <p className="mt-2.5 text-sm text-[var(--text-secondary)] leading-relaxed">
                A calm, intelligent assistant that clusters historical past papers using dense local semantics,
                isolates recurring question patterns, and cross-references your current lecture slides.
              </p>
            </div>

            {/* Central Setup Container */}
            <div className="bg-[var(--bg-card)] rounded-2xl border border-[var(--border-subtle)] p-7 shadow-xs space-y-6 transition-colors">
              {/* Course Input & Quick Picks */}
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                  Course Code or Name
                </label>
                <div className="relative">
                  <input
                    type="text"
                    value={course}
                    onChange={(e) => setCourse(e.target.value)}
                    placeholder="e.g. 11313, 14330, or Algorithms"
                    className="w-full px-4 py-3 text-base rounded-xl border border-[var(--border-medium)] bg-[var(--bg-input)] text-[var(--text-primary)] placeholder-[var(--text-muted)] focus:outline-none focus:ring-2 focus:ring-[#3a5546]/20 dark:focus:ring-[#446954]/30 focus:border-[#3a5546] dark:focus:border-[#446954] transition-all"
                  />
                </div>
                <div className="mt-2.5 flex flex-wrap items-center gap-2">
                  <span className="text-xs text-[var(--text-muted)]">Quick select:</span>
                  {quickPicks.map((qp) => (
                    <button
                      key={qp.label}
                      type="button"
                      onClick={() => setCourse(qp.query)}
                      className="text-xs px-2.5 py-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)] cursor-pointer transition-colors"
                    >
                      {qp.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Assessment Type & Mode Options */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-5 pt-1">
                {/* Assessment Type */}
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                    Target Assessment
                  </label>
                  <div className="grid grid-cols-3 gap-2">
                    {['midterm', 'final', 'quiz'].map((t) => (
                      <button
                        key={t}
                        type="button"
                        onClick={() => setExamType(t)}
                        className={`py-2 px-3 text-sm font-medium rounded-xl capitalize cursor-pointer border transition-all ${
                          examType === t
                            ? 'bg-[#3a5546] dark:bg-[#446954] text-white border-[#3a5546] dark:border-[#446954] shadow-xs'
                            : 'bg-[var(--bg-subtle)] text-[var(--text-secondary)] border-[var(--border-subtle)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]'
                        }`}
                      >
                        {t}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Sourcing Mode */}
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                    Data Source Mode
                  </label>
                  <div className="grid grid-cols-3 gap-2">
                    {[
                      { id: 'A', label: 'Archive' },
                      { id: 'B', label: 'Local Files' },
                      { id: 'C', label: 'Hybrid' }
                    ].map((m) => (
                      <button
                        key={m.id}
                        type="button"
                        onClick={() => setMode(m.id)}
                        className={`py-2 px-3 text-sm font-medium rounded-xl cursor-pointer border transition-all ${
                          mode === m.id
                            ? 'bg-[#3a5546] dark:bg-[#446954] text-white border-[#3a5546] dark:border-[#446954] shadow-xs'
                            : 'bg-[var(--bg-subtle)] text-[var(--text-secondary)] border-[var(--border-subtle)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]'
                        }`}
                      >
                        {m.label}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* Dual Explicit Drag-and-Drop Zones */}
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                    Upload Workspace Documents
                  </label>
                  {(examFiles.length > 0 || materialFiles.length > 0) && (
                    <button
                      type="button"
                      onClick={() => { setExamFiles([]); setMaterialFiles([]); }}
                      className="text-xs text-[var(--text-muted)] hover:text-[#cf222e] dark:hover:text-[#f85149] flex items-center space-x-1 cursor-pointer transition-colors"
                    >
                      <Trash2 className="w-3 h-3" />
                      <span>Clear all uploads</span>
                    </button>
                  )}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {/* Zone 1: Past Exams */}
                  <div className="flex flex-col space-y-2">
                    <div className="flex items-center justify-between text-xs font-medium text-[var(--text-primary)]">
                      <span className="flex items-center space-x-1.5">
                        <FileCheck className="w-3.5 h-3.5 text-[#3a5546] dark:text-[#7ee787]" />
                        <span>Upload Past Exams (PDF/Images)</span>
                      </span>
                      {examSuccessMsg && (
                        <span className="text-[11px] font-normal text-[#2e7d32] dark:text-[#7ee787] animate-in fade-in">
                          {examSuccessMsg}
                        </span>
                      )}
                    </div>

                    <div
                      onDragOver={(e) => { e.preventDefault(); setIsDraggingExams(true); }}
                      onDragLeave={(e) => { e.preventDefault(); setIsDraggingExams(false); }}
                      onDrop={(e) => {
                        e.preventDefault();
                        setIsDraggingExams(false);
                        if (e.dataTransfer.files?.length) handleUploadExams(e.dataTransfer.files);
                      }}
                      onClick={() => examInputRef.current?.click()}
                      className={`border-2 border-dashed rounded-xl p-5 text-center cursor-pointer transition-all flex flex-col items-center justify-center min-h-[135px] ${
                        isDraggingExams
                          ? 'border-[#3a5546] dark:border-[#7ee787] bg-[#3a5546]/10'
                          : 'border-[var(--border-medium)] bg-[var(--bg-subtle)]/60 hover:border-[#8c959f] hover:bg-[var(--bg-hover)]'
                      }`}
                    >
                      <input
                        type="file"
                        ref={examInputRef}
                        onChange={(e) => {
                          if (e.target.files?.length) handleUploadExams(e.target.files);
                        }}
                        multiple
                        accept=".pdf,.png,.jpg,.jpeg"
                        className="hidden"
                      />
                      {isUploadingExams ? (
                        <div className="flex items-center space-x-2 text-xs text-[#3a5546] dark:text-[#7ee787]">
                          <Loader2 className="w-4 h-4 animate-spin" />
                          <span>Buffering exams to ./past_papers...</span>
                        </div>
                      ) : (
                        <>
                          <UploadCloud className="w-6 h-6 text-[var(--text-muted)] mb-1.5 stroke-[1.5]" />
                          <p className="text-xs font-medium text-[var(--text-primary)]">
                            Drop past exam papers here
                          </p>
                          <p className="text-[11px] text-[var(--text-muted)] mt-0.5">
                            PDF or scanned images (PNG, JPG)
                          </p>
                        </>
                      )}
                    </div>

                    {/* Staged Exam Files */}
                    {examFiles.length > 0 && (
                      <div className="space-y-1.5 max-h-32 overflow-y-auto pr-1">
                        {examFiles.map((file, idx) => (
                          <div
                            key={idx}
                            className="flex items-center justify-between px-2.5 py-1.5 rounded-lg bg-[var(--bg-subtle)] border border-[var(--border-subtle)] text-[11px]"
                          >
                            <div className="flex items-center space-x-1.5 truncate pr-2">
                              <FileText className="w-3.5 h-3.5 text-[#3a5546] dark:text-[#7ee787] shrink-0" />
                              <span className="font-mono text-[var(--text-primary)] truncate">{file.name}</span>
                              <span className="text-[var(--text-muted)] shrink-0">({(file.size / 1024).toFixed(0)} KB)</span>
                            </div>
                            <button
                              type="button"
                              onClick={() => setExamFiles((prev) => prev.filter((_, i) => i !== idx))}
                              className="text-[var(--text-muted)] hover:text-[#cf222e] dark:hover:text-[#f85149] p-0.5 cursor-pointer"
                            >
                              ✕
                            </button>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Zone 2: Lecture Slides & Notes */}
                  <div className="flex flex-col space-y-2">
                    <div className="flex items-center justify-between text-xs font-medium text-[var(--text-primary)]">
                      <span className="flex items-center space-x-1.5">
                        <BookOpen className="w-3.5 h-3.5 text-[#3a5546] dark:text-[#7ee787]" />
                        <span>Upload Lecture Slides & Notes (PDF/PPT/DOCX)</span>
                      </span>
                      {materialSuccessMsg && (
                        <span className="text-[11px] font-normal text-[#2e7d32] dark:text-[#7ee787] animate-in fade-in">
                          {materialSuccessMsg}
                        </span>
                      )}
                    </div>

                    <div
                      onDragOver={(e) => { e.preventDefault(); setIsDraggingMaterials(true); }}
                      onDragLeave={(e) => { e.preventDefault(); setIsDraggingMaterials(false); }}
                      onDrop={(e) => {
                        e.preventDefault();
                        setIsDraggingMaterials(false);
                        if (e.dataTransfer.files?.length) handleUploadMaterials(e.dataTransfer.files);
                      }}
                      onClick={() => materialInputRef.current?.click()}
                      className={`border-2 border-dashed rounded-xl p-5 text-center cursor-pointer transition-all flex flex-col items-center justify-center min-h-[135px] ${
                        isDraggingMaterials
                          ? 'border-[#3a5546] dark:border-[#7ee787] bg-[#3a5546]/10'
                          : 'border-[var(--border-medium)] bg-[var(--bg-subtle)]/60 hover:border-[#8c959f] hover:bg-[var(--bg-hover)]'
                      }`}
                    >
                      <input
                        type="file"
                        ref={materialInputRef}
                        onChange={(e) => {
                          if (e.target.files?.length) handleUploadMaterials(e.target.files);
                        }}
                        multiple
                        accept=".pdf,.docx,.ppt,.pptx,.txt"
                        className="hidden"
                      />
                      {isUploadingMaterials ? (
                        <div className="flex items-center space-x-2 text-xs text-[#3a5546] dark:text-[#7ee787]">
                          <Loader2 className="w-4 h-4 animate-spin" />
                          <span>Buffering materials to ./course_materials...</span>
                        </div>
                      ) : (
                        <>
                          <UploadCloud className="w-6 h-6 text-[var(--text-muted)] mb-1.5 stroke-[1.5]" />
                          <p className="text-xs font-medium text-[var(--text-primary)]">
                            Drop slides or lecture notes here
                          </p>
                          <p className="text-[11px] text-[var(--text-muted)] mt-0.5">
                            PDF, PPT, DOCX, or notes
                          </p>
                        </>
                      )}
                    </div>

                    {/* Staged Material Files */}
                    {materialFiles.length > 0 && (
                      <div className="space-y-1.5 max-h-32 overflow-y-auto pr-1">
                        {materialFiles.map((file, idx) => (
                          <div
                            key={idx}
                            className="flex items-center justify-between px-2.5 py-1.5 rounded-lg bg-[var(--bg-subtle)] border border-[var(--border-subtle)] text-[11px]"
                          >
                            <div className="flex items-center space-x-1.5 truncate pr-2">
                              <FileText className="w-3.5 h-3.5 text-[#3a5546] dark:text-[#7ee787] shrink-0" />
                              <span className="font-mono text-[var(--text-primary)] truncate">{file.name}</span>
                              <span className="text-[var(--text-muted)] shrink-0">({(file.size / 1024).toFixed(0)} KB)</span>
                            </div>
                            <button
                              type="button"
                              onClick={() => setMaterialFiles((prev) => prev.filter((_, i) => i !== idx))}
                              className="text-[var(--text-muted)] hover:text-[#cf222e] dark:hover:text-[#f85149] p-0.5 cursor-pointer"
                            >
                              ✕
                            </button>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* Workspace Wipe Toggle & Action Trigger */}
              <div className="pt-2 border-t border-[var(--border-subtle)] flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                <label className="flex items-center space-x-2 text-xs text-[var(--text-secondary)] cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={wipeFirst}
                    onChange={(e) => setWipeFirst(e.target.checked)}
                    className="rounded border-[var(--border-medium)] bg-[var(--bg-input)] text-[#3a5546] dark:text-[#446954] focus:ring-[#3a5546]/20"
                  />
                  <span>Wipe previous course data before starting</span>
                </label>

                <button
                  type="button"
                  onClick={handleRun}
                  disabled={isLoading}
                  className="w-full sm:w-auto px-7 py-3 rounded-xl bg-[#3a5546] hover:bg-[#2d4236] dark:bg-[#446954] dark:hover:bg-[#507b63] text-white font-medium text-sm shadow-xs transition-all flex items-center justify-center space-x-2 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {isLoading ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>Synthesizing...</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="w-4 h-4" />
                      <span>Run Prediction Engine</span>
                    </>
                  )}
                </button>
              </div>
            </div>

            {/* Error Card */}
            {error && (
              <div className="p-4 rounded-xl bg-[#fdf2f2] dark:bg-[#2b1619] border border-[#f8d7da] dark:border-[#4d1f24] text-[#991b1b] dark:text-[#f87171] text-sm flex items-start space-x-3">
                <AlertCircle className="w-5 h-5 shrink-0 mt-0.5 text-[#cf222e] dark:text-[#f85149]" />
                <div>
                  <p className="font-semibold">Pipeline Interrupted</p>
                  <p className="text-xs mt-1 text-[#b91c1c] dark:text-[#fca5a5]">{error}</p>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Loading Breathing Animation */}
        {isLoading && (
          <div className="my-16 max-w-lg mx-auto text-center space-y-6">
            <div className="relative w-16 h-16 mx-auto flex items-center justify-center">
              <div className="absolute inset-0 rounded-full bg-[#3a5546]/10 dark:bg-[#446954]/20 animate-ping"></div>
              <div className="w-12 h-12 rounded-full bg-[#3a5546]/10 dark:bg-[#446954]/25 text-[#3a5546] dark:text-[#7ee787] flex items-center justify-center font-serif text-lg">
                Ψ
              </div>
            </div>

            <div>
              <h3 className="text-lg font-serif font-medium text-[var(--text-primary)]">Analyzing Exam Dynamics</h3>
              <p className="text-xs text-[var(--text-muted)] mt-1">Please relax while the semantic graph is constructed.</p>
            </div>

            <div className="p-4 rounded-xl bg-[var(--bg-card)] border border-[var(--border-subtle)] shadow-xs text-xs font-mono text-[var(--text-secondary)]">
              <span className="text-[#3a5546] dark:text-[#7ee787] mr-2">●</span>
              {loadingStep === 0 && "Connecting to PSUT Archive & clearing stale workspace..."}
              {loadingStep === 1 && "Ingesting exam PDFs & extracting questions (PyMuPDF / OCR)..."}
              {loadingStep === 2 && "Computing dense FastEmbed vector embeddings..."}
              {loadingStep === 3 && "Building similarity graph & Louvain community clustering..."}
              {loadingStep === 4 && "Cross-referencing syllabus delta & computing probability..."}
            </div>
          </div>
        )}

        {/* Results Screen */}
        {result && !isLoading && (
          <div className="space-y-6 animate-in fade-in duration-400">
            {/* Header & Quick Actions */}
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-4 border-b border-[var(--border-subtle)]">
              <div>
                <span className="text-xs uppercase tracking-wider font-semibold text-[var(--text-muted)]">
                  Prediction Deliverable
                </span>
                <h2 className="text-2xl font-serif text-[var(--text-primary)] mt-0.5">
                  {result.course_name || course}
                </h2>
                <div className="flex items-center space-x-2 text-xs text-[var(--text-secondary)] mt-1">
                  <span className="capitalize font-medium text-[#3a5546] dark:text-[#7ee787]">
                    {result.target_exam || examType}
                  </span>
                  <span>•</span>
                  <span>State: {result.state || result.status}</span>
                </div>
              </div>

              <div className="flex items-center space-x-2">
                <button
                  onClick={handleCopy}
                  className="px-3.5 py-1.5 rounded-lg border border-[var(--border-medium)] bg-[var(--bg-card)] text-xs font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)] flex items-center space-x-1.5 cursor-pointer transition-colors shadow-2xs"
                >
                  {copied ? <Check className="w-3.5 h-3.5 text-[#1a7f37] dark:text-[#7ee787]" /> : <Copy className="w-3.5 h-3.5" />}
                  <span>{copied ? 'Copied' : 'Copy'}</span>
                </button>
                <button
                  onClick={handleDownload}
                  className="px-3.5 py-1.5 rounded-lg border border-[#3a5546] dark:border-[#446954] bg-[#3a5546] dark:bg-[#446954] text-white text-xs font-medium hover:bg-[#2e4337] dark:hover:bg-[#507b63] flex items-center space-x-1.5 cursor-pointer transition-colors shadow-2xs"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Download .md</span>
                </button>
                <button
                  onClick={handleStartScientificStudy}
                  className="px-3.5 py-1.5 rounded-lg border border-[#30483a] dark:border-[#3b5d47] bg-[#283b30] dark:bg-[#324f3c] text-white text-xs font-medium hover:bg-[#1f2f26] dark:hover:bg-[#3d6049] flex items-center space-x-1.5 cursor-pointer transition-colors shadow-2xs"
                  title="Copy tutor prompt and open NotebookLM"
                >
                  {studyRedirecting ? (
                    <>
                      <Check className="w-3.5 h-3.5 text-[#7ee787]" />
                      <span>Copied! Redirecting...</span>
                    </>
                  ) : (
                    <span>🧠 Start Scientific Study</span>
                  )}
                </button>
                <button
                  onClick={() => setResult(null)}
                  className="px-3 py-1.5 rounded-lg border border-[var(--border-medium)] bg-[var(--bg-card)] text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-hover)] cursor-pointer transition-colors"
                >
                  Back
                </button>
              </div>
            </div>

            {/* Safe State Variables & Payload Extraction */}
            {(() => {
              const markdownText = result.markdown_content || result.report_markdown || result.report || result.markdown || '';
              const isState3 = result.state === 'STATE_3' || result.status === 'hard_stop';
              const isState2 = result.state === 'STATE_2' || result.status === 'fallback_mock_generated';
              const isState1 = result.state === 'STATE_1' || result.status === 'success' || (!isState2 && !isState3);

              if (isState3) {
                return (
                  <div className="p-6 rounded-2xl bg-[#fff5f5] dark:bg-[#2b1619] border border-[#fde2e2] dark:border-[#4d1f24] text-[#991b1b] dark:text-[#f87171]">
                    <h3 className="text-base font-semibold text-[#b91c1c] dark:text-[#f87171] flex items-center space-x-2">
                      <AlertCircle className="w-5 h-5 text-[#dc2626] dark:text-[#f85149]" />
                      <span>CRITICAL HALT: Pre-Flight Data Check Failed</span>
                    </h3>
                    <p className="text-sm mt-2 text-[#7f1d1d] dark:text-[#fca5a5] leading-relaxed">
                      0 historical past exam papers and 0 lecture slides were found. The engine refuses to generate speculative predictions blind.
                    </p>
                    <p className="text-xs mt-3 text-[#991b1b] dark:text-[#f87171]">
                      Please drop exam PDFs into the upload zone above or verify the 5-digit course code.
                    </p>
                  </div>
                );
              }

              if (isState2) {
                return (
                  <div className="space-y-6">
                    <div className="p-5 rounded-2xl bg-[#fffbf0] dark:bg-[#271d10] border border-[#fae8b6] dark:border-[#473216] text-[#92400e] dark:text-[#fcd34d]">
                      <div className="flex items-start space-x-3">
                        <Compass className="w-5 h-5 text-[#b45309] dark:text-[#f59e0b] shrink-0 mt-0.5" />
                        <div>
                          <h3 className="text-sm font-semibold text-[#b45309] dark:text-[#f59e0b]">
                            Curriculum-Grounded Synthesis Activated (0 Historical Papers Found)
                          </h3>
                          <p className="text-xs text-[#92400e] dark:text-[#fef3c7] mt-1 leading-relaxed">
                            Recurrence prediction was deliberately bypassed to avoid hallucinating artificial probabilities.
                            Instead, the engine synthesized a comprehensive syllabus revision guide and 5 representative mock exam questions directly from your lecture slides.
                          </p>
                        </div>
                      </div>
                    </div>

                    <div className="bg-[var(--bg-card)] rounded-2xl border border-[var(--border-subtle)] p-8 shadow-xs transition-colors">
                      {markdownText ? (
                        <div className="markdown-reader max-w-none">
                          <ReactMarkdown remarkPlugins={[remarkGfm]}>
                            {markdownText}
                          </ReactMarkdown>
                        </div>
                      ) : (
                        <p className="text-sm text-[var(--text-muted)] italic">No markdown report text found.</p>
                      )}
                    </div>
                  </div>
                );
              }

              // isState1: Normal Success Mode
              return (
                <div className="space-y-6">
                  {/* Visual Tab Navigation */}
                  <div className="flex space-x-1 border-b border-[var(--border-subtle)] mb-6">
                    {[
                      { id: 'report', label: '📖 Prediction Report' },
                      { id: 'archetypes', label: `🏆 Archetypes (${result.clusters?.length || 0})` },
                      { id: 'delta', label: '⚖️ Syllabus Delta' }
                    ].map((tab) => (
                      <button
                        key={tab.id}
                        onClick={() => setActiveTab(tab.id)}
                        className={`px-4 py-2 text-xs font-medium border-b-2 cursor-pointer transition-all ${
                          activeTab === tab.id
                            ? 'border-[#3a5546] dark:border-[#7ee787] text-[#3a5546] dark:text-[#7ee787] font-semibold'
                            : 'border-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
                        }`}
                      >
                        {tab.label}
                      </button>
                    ))}
                  </div>

                  {/* Tab: Markdown Prediction Report */}
                  {activeTab === 'report' && (
                    <div className="bg-[var(--bg-card)] rounded-2xl border border-[var(--border-subtle)] p-8 shadow-xs transition-colors">
                      {markdownText ? (
                        <div className="markdown-reader max-w-none">
                          <ReactMarkdown remarkPlugins={[remarkGfm]}>
                            {markdownText}
                          </ReactMarkdown>
                        </div>
                      ) : (
                        <p className="text-sm text-[var(--text-muted)] italic">No report text available.</p>
                      )}
                    </div>
                  )}

                  {/* Tab: Archetypes */}
                  {activeTab === 'archetypes' && result.clusters && (
                    <div className="space-y-4">
                      {result.clusters.map((c, idx) => {
                        const prob = c.predicted_probability_pct || 50;
                        const isHigh = prob >= 75;
                        const isExpanded = expandedArchetype === idx;

                        return (
                          <div
                            key={idx}
                            className="bg-[var(--bg-card)] rounded-xl border border-[var(--border-subtle)] p-5 shadow-2xs hover:border-[var(--border-medium)] transition-all"
                          >
                            <div className="flex items-center justify-between">
                              <div className="flex items-center space-x-3">
                                <span className="text-xs font-mono font-semibold px-2 py-0.5 rounded-md bg-[var(--bg-subtle)] border border-[var(--border-subtle)] text-[var(--text-secondary)]">
                                  #{idx + 1}
                                </span>
                                <h3 className="text-base font-semibold text-[var(--text-primary)] m-0">
                                  {c.concept}
                                </h3>
                              </div>

                              <div className="flex items-center space-x-3">
                                <div className="text-right">
                                  <span className={`text-base font-bold ${isHigh ? 'text-[#2e7d32] dark:text-[#7ee787]' : 'text-[#b45309] dark:text-[#fbbf24]'}`}>
                                    {prob}%
                                  </span>
                                  <span className="block text-[10px] text-[var(--text-muted)] uppercase tracking-wider">
                                    Probability
                                  </span>
                                </div>
                                <button
                                  onClick={() => setExpandedArchetype(isExpanded ? -1 : idx)}
                                  className="p-1 text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
                                >
                                  {isExpanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                                </button>
                              </div>
                            </div>

                            {/* Soft Probability Bar */}
                            <div className="w-full h-1.5 bg-[var(--bg-subtle)] rounded-full overflow-hidden my-3">
                              <div
                                className={`h-full rounded-full transition-all duration-500 ${
                                  isHigh ? 'bg-[#3a5546] dark:bg-[#7ee787]' : 'bg-[#c29348] dark:bg-[#f59e0b]'
                                }`}
                                style={{ width: `${prob}%` }}
                              ></div>
                            </div>

                            <div className="flex flex-wrap items-center gap-4 text-xs text-[var(--text-secondary)]">
                              <div>🔁 <b>Historical Recurrence:</b> {c.recurrence_count}x</div>
                              <div>🎯 <b>Points Weight:</b> {c.average_points} Marks</div>
                              {c.matched_material?.chapter_or_slide && (
                                <div>📚 <b>Slide:</b> {c.matched_material.chapter_or_slide}</div>
                              )}
                            </div>

                            {/* Expanded Archetype Question Text */}
                            {isExpanded && c.representative_question && (
                              <div className="mt-4 pt-3 border-t border-[var(--border-subtle)] text-xs">
                                <p className="font-semibold text-[var(--text-primary)] mb-1">
                                  Representative Exam Problem Formulation:
                                </p>
                                <pre className="p-3 rounded-lg bg-[var(--bg-subtle)] border border-[var(--border-subtle)] overflow-x-auto text-[var(--text-primary)] font-mono leading-relaxed">
                                  {c.representative_question.text}
                                </pre>
                                {c.variant_analysis && (
                                  <p className="mt-2 text-[var(--text-secondary)]">
                                    <b>Variation Mechanics:</b> {c.variant_analysis}
                                  </p>
                                )}
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {/* Tab: Syllabus Delta */}
                  {activeTab === 'delta' && result.syllabus_delta && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                      {/* Untested Topics */}
                      <div className="bg-[var(--bg-card)] rounded-xl border border-[var(--border-subtle)] p-5">
                        <h3 className="text-sm font-semibold text-[#b45309] dark:text-[#f59e0b] flex items-center space-x-1.5 mb-2">
                          <span>🚨 Untested New Topics (Surprise Candidates)</span>
                        </h3>
                        <p className="text-xs text-[var(--text-muted)] mb-3">
                          Present in lecture notes but have never appeared in historical past papers.
                        </p>
                        <div className="space-y-2">
                          {result.syllabus_delta.untested_topics?.slice(0, 8).map((u, i) => (
                            <div key={i} className="p-2.5 rounded-lg bg-[var(--bg-subtle)] border border-[var(--border-subtle)] text-xs">
                              <p className="font-medium text-[var(--text-primary)]">{u.chapter_title}</p>
                              <p className="text-[11px] text-[var(--text-muted)] truncate font-mono mt-0.5">{u.filename}</p>
                            </div>
                          ))}
                        </div>
                      </div>

                      {/* Obsolete Topics */}
                      <div className="bg-[var(--bg-card)] rounded-xl border border-[var(--border-subtle)] p-5">
                        <h3 className="text-sm font-semibold text-[var(--text-secondary)] flex items-center space-x-1.5 mb-2">
                          <span>🗑️ Deprecated / Historical Only</span>
                        </h3>
                        <p className="text-xs text-[var(--text-muted)] mb-3">
                          Appeared in old exams but pruned from active lecture slides.
                        </p>
                        <div className="space-y-2">
                          {result.syllabus_delta.obsolete_topics?.length > 0 ? (
                            result.syllabus_delta.obsolete_topics.map((o, i) => (
                              <div key={i} className="p-2.5 rounded-lg bg-[var(--bg-subtle)] border border-[var(--border-subtle)] text-xs">
                                <p className="font-medium text-[var(--text-primary)]">{o.concept}</p>
                                <p className="text-[11px] text-[var(--text-muted)]">Last seen: {o.last_seen}</p>
                              </div>
                            ))
                          ) : (
                            <p className="text-xs text-[var(--text-muted)] italic">
                              No obsolete topics found. Historical exams remain aligned with current syllabus.
                            </p>
                          )}
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              );
            })()}
          </div>
        )}
      </main>

      {/* Relaxing Footer */}
      <footer className="border-t border-[var(--border-subtle)] py-6 text-center text-xs text-[var(--text-muted)] transition-colors">
        Antigravity Autonomous Academic Intelligence • FastEmbed + Louvain Community Clustering
      </footer>

      {/* Scientific Study Toast Notification */}
      {studyRedirecting && (
        <div className="fixed bottom-6 right-6 z-50 flex items-center space-x-2.5 bg-[#1b2620] dark:bg-[#16221b] text-white border border-[#2e4d39] px-4 py-2.5 rounded-xl shadow-lg transition-all animate-in fade-in slide-in-from-bottom-2">
          <Check className="w-4 h-4 text-[#7ee787] shrink-0" />
          <div className="text-xs">
            <span className="font-semibold text-[#7ee787]">Copied!</span> Redirecting to NotebookLM...
          </div>
        </div>
      )}
    </div>
  );
}
