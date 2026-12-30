import {
  formatTime,
  parseSRT,
  cropAt,
  toSRT,
  proposeClips,
  buildMotionCards,
  percentageValue,
  downloadBlob,
  createRenderer,
  exportVideo,
  loadBroll,
} from "./engine.js";
const $ = (id) => document.getElementById(id),
  all = (s) => [...document.querySelectorAll(s)];
const video = $("sourceVideo"),
  canvas = $("previewCanvas");
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const presetKey="klipin-personal-preset-v1";
function readPreset(){
  try {const p=JSON.parse(localStorage.getItem(presetKey)||"null");
    if(!p)return null;
    return {podcastPreset:validPodcast(p.podcastPreset),brand:String(p.brand||"").slice(0,32),theme:["studio","bold","clean"].includes(p.theme)?p.theme:"studio",
      aspect:["9:16","1:1","16:9"].includes(p.aspect)?p.aspect:"9:16",width:[360,720,1080].includes(p.width)?p.width:720,
      captionGroup:p.captionGroup==="standard"?"standard":"punch",
      captionPosition:p.captionPosition==="standard"?"standard":"safe",renderProfile:["fast","balanced","quality"].includes(p.renderProfile)?p.renderProfile:"balanced",deliveryPackage:p.deliveryPackage!==false,
      graphicsMode:["cinematic","editorial","overlay","compact"].includes(p.graphicsMode)?p.graphicsMode:"cinematic",
      framingMode:["speaker","light","face"].includes(p.framingMode)?p.framingMode:"speaker"};
  }catch{return null;}
}
function validPodcast(value) {
  return ["cinematic", "hybrid"].includes(value) ? value : "clean";
}
let controlDefaults = null;
const fresh = () => ({
  start: 0,
  end: 0,
  aspect: "9:16",
  cropX: 0.5,
  cropY: 0.5,
  zoom: 1,
  captionGroup: "punch",
  captionPosition: "safe",
  renderProfile: "balanced",
  deliveryPackage: true,
  graphicsMode: "cinematic",
  podcastPreset: "clean",
  openingEnabled: false,
  framingMode: "speaker",
  cropKeyframes: [],
  trackingInfo: null,
  fit: "cover",
  theme: "studio",
  captions: [],
  captionsEnabled: true,
  wordHighlight: true,
  motionEnabled: true,
  motionCards: [],
  broll: [],
  brand: "",
  title: "",
  width: 720,
  normalizeAudio: true,
  ...(readPreset()||{}),
  ...(controlDefaults ? {width:controlDefaults.width,renderProfile:controlDefaults.render_profile}:{}),
});
let state = fresh(),
  source = null,
  sourceUrl = null,
  sourceName = "",
  sourceSize = 0,
  sourceDuration = 0,
  mediaId = null,
  health = {},
  moments = [],
  selected = new Set(),
  activeMoment = null,
  target = 30,
  jobBusy = false,
  exportAbort = null,
  previewPlaying = false,
  pendingProject = null,
  pendingAuto = null,
  currentJobId = null,
  projectId = null,
  waveform = null,
  autoResult = null;
const renderer = createRenderer(canvas, video, () => state);
const el = (tag, cls, text) => {
  let x = document.createElement(tag);
  if (cls) x.className = cls;
  if (text != null) x.textContent = text;
  return x;
};
const svg = (name) => {
  const x = document.createElementNS("http://www.w3.org/2000/svg", "svg"),
    u = document.createElementNS(x.namespaceURI, "use");
  u.setAttribute("href", "#i-" + name);
  x.append(u);
  return x;
};
function toast(message, type = "info") {
  const box = el("div", "toast " + type);
  box.append(
    svg(type === "error" ? "info" : type === "success" ? "check" : "info"),
    el("span", "", String(message)),
  );
  $("toastRegion").append(box);
  setTimeout(() => box.remove(), 5500);
}
function dialog(id) {
  const d = $(id);
  if (!d.open) d.showModal();
}
function close(id) {
  if ($(id).open) $(id).close();
}
const valid = () =>
  sourceDuration > 0 &&
  state.end > state.start &&
  state.end <= sourceDuration + 0.02;
function downloadText(text, name, mime = "text/plain") {
  downloadBlob(new Blob([text], { type: mime }), name);
}
function slug(name = sourceName) {
  return (
    name
      .replace(/\.[^.]+$/, "")
      .replace(/[^a-z0-9_-]+/gi, "-")
      .slice(0, 60) || "klipin"
  );
}
function filename(ext, clip = state) {
  return `${slug()}-${Math.round(clip.start * 10)}-${Math.round(clip.end * 10)}.${ext}`;
}
function setPlayIcon(id, on) {
  const use = $(id).querySelector("use");
  use?.setAttribute("href", "#i-" + (on ? "pause" : "play"));
  $(id).setAttribute("aria-label", on ? "Jeda video" : "Putar video");
}
function seek(t) {
  if (!sourceDuration) return;
  video.currentTime = clamp(t, 0, sourceDuration);
  updatePlayhead();
}
function setRange(a, b, seekStart = true, keepTracking = false) {
  if (!sourceDuration) return;
  state.start = clamp(Number(a) || 0, 0, Math.max(0, sourceDuration - 0.1));
  state.end = clamp(
    Number(b) || 0,
    state.start + 0.1,
    Math.min(sourceDuration, state.start + 180),
  );
  if (!keepTracking) { state.cropKeyframes = []; state.trackingInfo = null; }
  if (seekStart) seek(state.start);
  sync();
}
function updatePlayhead() {
  const time = video.currentTime || 0;
  $("seekBar").value = String(time);
  $("timelineTime").textContent = formatTime(time, true);
  $("previewTime").textContent =
    `${formatTime(Math.max(0, time - state.start))} / ${formatTime(Math.max(0, state.end - state.start))}`;
  all(".track-playhead").forEach(
    (p) =>
      (p.style.left = `${sourceDuration ? (time / sourceDuration) * 100 : 0}%`),
  );
  if (valid()) renderer.render();
}
function rangeBlock(lane, start, end, cls, text) {
  if (!sourceDuration) return;
  const left = (clamp(start, 0, sourceDuration) / sourceDuration) * 100,
    right = (clamp(end, 0, sourceDuration) / sourceDuration) * 100;
  if (right <= left) return;
  let b = el("span", "track-block " + cls, text);
  b.style.left = left + "%";
  b.style.width = right - left + "%";
  b.title = `${text} · ${formatTime(start)}–${formatTime(end)}`;
  lane.append(b);
}
function tracks() {
  for (const id of [
    "videoTrack",
    "speakerTrack",
    "cropTrack",
    "captionTrack",
    "motionTrack",
    "audioTrack",
  ]) {
    $(id).replaceChildren();
    if (!sourceDuration && id === "videoTrack")
      $(id).append(
        el("span", "track-empty", "Impor video untuk melihat timeline"),
      );
  }
  if (!sourceDuration) return;
  rangeBlock(
    $("videoTrack"),
    state.start,
    state.end,
    "video-block",
    "Video terpilih",
  );
  if (!$("demoFlag").hidden)
    rangeBlock(
      $("audioTrack"),
      0,
      sourceDuration,
      "audio-block",
      "Demo tanpa audio",
    );
  else
    rangeBlock(
      $("audioTrack"),
      0,
      sourceDuration,
      "audio-block",
      "Audio sumber (jika ada)",
    );
  if (waveform) {
    const lane = $("audioTrack");
    lane.replaceChildren();
    if (!waveform.has_audio)
      lane.append(el("span", "track-empty", "Tidak ada audio"));
    else if (waveform.peaks.length) {
      const bars = el("div", "wave-bars");
      const max = Math.max(...waveform.peaks, 0.02);
      for (const peak of waveform.peaks) {
        const b = el("span", "wave-bar");
        b.style.height = `${Math.max(2, (100 * peak) / max)}%`;
        bars.append(b);
      }
      bars.setAttribute(
        "aria-label",
        "Waveform dari audio asli, diskalakan sesuai puncak",
      );
      lane.append(bars);
    }
  }
  if (state.captionsEnabled)
    state.captions
      .slice(0, 2500)
      .forEach((c) =>
        rangeBlock($("captionTrack"), c.start, c.end, "caption-block", c.text),
      );
  if (state.openingEnabled)
    rangeBlock($("motionTrack"), state.start, state.start + Math.min(2,(state.end-state.start)/3), "motion-block", "Foto pembuka");
  if (state.motionEnabled)
    state.motionCards.forEach((c) =>
      rangeBlock($("motionTrack"), c.start, c.end, "motion-block", c.value),
    );
  state.broll.forEach((c) =>
    rangeBlock($("motionTrack"), c.start, c.end, "broll-block", "B-roll"),
  );
  if (Array.isArray(state.trackingInfo?.speaker_segments) && state.trackingInfo.speaker_segments.length) {
    state.trackingInfo.speaker_segments.forEach((seg) =>
      rangeBlock($("speakerTrack"), seg.start, seg.end, "speaker-block speaker-" + (seg.speaker % 4), "Speaker " + seg.speaker + " (estimasi)"));
  } else {
    $("speakerTrack").append(el("span", "track-empty", state.trackingInfo?.manualEdited && !state.trackingInfo?.method ? "Crop manual · belum ada analisis speaker" : state.trackingInfo ? "Tidak ada bukti AV kuat · fallback" : "Belum dianalisis"));
  }
  if(state.cropKeyframes.length){
    state.cropKeyframes.forEach(point=>{
      const b=el("button","crop-marker");b.type="button";b.style.left=clamp(point.time/sourceDuration*100,0,100)+"%";
      b.title=b.getAttribute("aria-label")||formatTime(point.time,true)+" · X "+Math.round(point.x*100)+"% · Y "+Math.round((point.y??.5)*100)+"%";
      b.setAttribute("aria-label",b.title);b.onclick=(e)=>{e.stopPropagation();openKeyframes(point.time);};$("cropTrack").append(b);
    });
  }else $("cropTrack").append(el("span","track-empty","Crop statis"));
  for (const id of ["videoTrack", "speakerTrack", "cropTrack", "captionTrack", "motionTrack", "audioTrack"])
    $(id).append(el("span", "track-playhead"));
  updatePlayhead();
}
function saveMomentPlan() {
  const c = moments.find((m) => m.id === activeMoment && m.automatic);
  if (!c) return;
  Object.assign(c, {
    start: state.start,
    end: state.end,
    overlayTitle: state.title,
    openingEnabled: state.openingEnabled,
    cropKeyframes: structuredClone(state.cropKeyframes),
    tracking: structuredClone(state.trackingInfo),
    cropX: state.cropX,
    cropY: state.cropY,
    zoom: state.zoom,
    aspect: state.aspect,
    motionCards: structuredClone(state.motionCards),
  });
}
function activateMoment(c) {
  if (activeMoment !== c.id) saveMomentPlan();
  activeMoment = c.id;
  state.openingEnabled = !!(c.automatic && c.openingEnabled);
  state.title = (c.automatic ? (c.overlayTitle ?? "") : c.title).slice(0, 100);
  state.cropKeyframes =
    c.aspect === state.aspect ? structuredClone(c.cropKeyframes || []) : [];
  state.trackingInfo = c.aspect === state.aspect ? structuredClone(c.tracking || null) : null;
  state.zoom = c.automatic && c.aspect === state.aspect ? clamp(Number(c.zoom)||1,1,1.25) : 1;
  if (c.automatic) {
    state.cropX = c.aspect === state.aspect ? (c.cropX ?? 0.5) : 0.5;
    state.cropY = c.aspect === state.aspect ? (c.cropY ?? 0.5) : 0.5;
    state.motionCards = structuredClone(c.motionCards || []);
  }
  setRange(c.start, c.end, true, true);
  momentList();
}
function showAutoResult(result) {
  autoResult = result;
  $("autoStatus").hidden = !result;
  if (!result) return;
  const choices = {
    provided: "SRT / transkrip tersedia",
    "faster-whisper": "Whisper AI",
    deepgram: "Deepgram Nova-3",
    elevenlabs: "ElevenLabs Scribe v3",
    none: "Tanpa transkrip",
  };
  const methods = {
    semantic: "LLM editorial",
    hermes: "Hermes AI Director",
    embedding: "AI embedding multilingual",
    editorial: "Editorial kontekstual",
    transcript: "aturan isi transkrip",
    "audio-energy": "energi audio",
    interval: "interval waktu",
  };
  const detected = result.clips.filter(
    (c) => c.tracking?.detections > 0,
  ).length;
  const av = result.clips.filter(c => c.tracking?.active_speaker_samples > 0).length;
  const switches = result.clips.reduce((n,c)=>n+(c.tracking?.speaker_switches || 0),0);
  const cards = result.clips.reduce(
    (n, c) => n + (c.motionCards?.length || 0),
    0,
  );
  $("autoStatusTitle").textContent = result.export
    ? `${result.clips.length} klip · MP4 siap`
    : `${result.clips.length} rencana klip`;
  $("autoStatusDetail").textContent =
    `${choices[result.transcript_method] || "Transkrip"} · ${methods[result.clipping_method] || "clipping"} · ${result.clips.filter(c=>c.tracking?.vision_method==="mediapipe-landmark").length} klip neural landmark · ${av} klip dengan bukti speaker AV · ${switches} pergantian estimasi · ${detected} klip dengan wajah · ${cards} motion cards`;
  if(result.quality) $("autoStatusDetail").textContent += ` · ${result.quality.review_count} klip ditandai untuk tinjauan`;
  const director=result.director;
  if(director?.status==="ok"){
    const route=director.provider==="opencode-go"?"OpenCode Go":director.provider==="ai-gateway"?"Vercel AI Gateway":"Provider tidak diketahui";
    $("autoStatusDetail").textContent += ` · ${route} / ${director.model}${director.fallback_used?" (rute cadangan)":""} · ${director.candidate_count} kandidat`;
    if(Number.isInteger(director.usage?.total_tokens)) $("autoStatusDetail").textContent += ` · ${director.usage.total_tokens.toLocaleString("id-ID")} token (laporan Hermes)`;
  } else if(director?.status==="local_fallback") {
    $("autoStatusDetail").textContent += " · Hermes gagal → editorial lokal";
  } else if(director?.status==="skipped") {
    $("autoStatusDetail").textContent += " · Hermes dilewati";
  }
  $("autoWarnings").textContent = result.warnings?.join(" ") || "";
  $("autoWarnings").hidden = !result.warnings?.length;
  $("downloadAuto").hidden = !result.export;
}
$("downloadAuto").onclick = () => {
  if (!autoResult?.export) return;
  const a = el("a");
  a.href = autoResult.export.url;
  a.download = autoResult.export.filename;
  document.body.append(a);
  a.click();
  a.remove();
};
function momentList() {
  const box = $("momentList");
  box.replaceChildren();
  if (!moments.length) {
    const outer = el("div", "moments-empty"),
      icon = el("span", "empty-line-icon");
    icon.append(svg("caption"));
    let msg = el("div");
    msg.append(
      el(
        "strong",
        "",
        state.captions.length ? "Belum ada kandidat" : "Temukan momen terbaik.",
      ),
      el(
        "p",
        "",
        state.captions.length
          ? "Klik Cari momen atau atur trim secara manual."
          : "Impor subtitle atau gunakan transkripsi AI lokal.",
      ),
    );
    outer.append(icon, msg);
    box.append(outer);
  } else
    moments.forEach((c, i) => {
      const row = el(
        "div",
        "moment-card" + (c.id === activeMoment ? " selected" : ""),
      );
      const checkbox = el("input");
      checkbox.type = "checkbox";
      checkbox.checked = selected.has(c.id);
      checkbox.setAttribute(
        "aria-label",
        "Pilih klip " + (i + 1) + " untuk batch",
      );
      checkbox.addEventListener("change", () => {
        checkbox.checked ? selected.add(c.id) : selected.delete(c.id);
        updateActions();
      });
      const button = el("button", "moment-pick");
      button.type = "button";
      button.style.cssText =
        "display:flex;gap:9px;flex:1;text-align:left;min-width:0;background:none;border:0;padding:0";
      const copy = el("div", "moment-copy");
      copy.append(
        el("strong", "", c.title),
        el("p", "", c.reason),
        el(
          "span",
          "moment-time",
          `${formatTime(c.start)}–${formatTime(c.end)} · ${Math.round(c.end - c.start)} dtk`,
        ),
      );
      if (["semantic", "embedding", "editorial"].includes(c.method))
        copy.append(
          el("span", "moment-score", `Skor editorial ${c.score}/100`),
        );
      if (c.editorial) {
        const e = c.editorial;
        copy.append(el("span", "editorial-signals", `Hook ${e.hook} · konteks ${e.context} · penutup ${e.closure}${e.coherence != null ? " · koherensi " + e.coherence : ""}${e.focus != null ? " · topik "+e.focus : ""}`));
      }
      button.append(
        el("span", "moment-index", String(i + 1).padStart(2, "0")),
        copy,
      );
      if (c.automatic) {
        const f = c.tracking || {};
        const track = f.active_speaker_samples ? `Speaker AV ${f.active_speaker_samples}/${f.samples} · ${f.speaker_switches} pergantian (estimasi)` : f.detections ? `Fallback wajah ${f.detections}/${f.samples}` : "Crop tengah/manual";
        copy.append(
          el(
            "span",
            "auto-card-detail",
            `${track} · ${c.motionCards?.length || 0} motion`,
          ),
        );
      }
      if(c.quality){
        const labels={no_grounded_transcript:"Tanpa kutipan utuh",low_caption_coverage:"Cakupan subtitle rendah",dependent_opening:"Pembuka perlu konteks",review_ending:"Cek akhir kalimat",no_face_evidence:"Wajah belum terdeteksi",ambiguous_speaker:"Speaker ambigu",no_safe_motion:"Tidak ada motion yang aman"};
        if(c.quality.flags?.length) copy.append(el("span","quality-flag",c.quality.flags.map(f=>labels[f]||f).join(" · ")));
        if(c.quality.description) copy.append(el("p","clip-excerpt",c.quality.description));
        if(c.tracking?.fusion_samples) copy.append(el("span","editorial-signals",`Fusion diarization: ${c.tracking.fusion_samples} sampel (estimasi)`));
        if(c.zoom>1) copy.append(el("span","editorial-signals",`Smart zoom ${Math.round(c.zoom*100)}%`));
      }
      button.onclick = () => activateMoment(c);
      row.append(checkbox, button);
      box.append(row);
    });
  updateActions();
}
const sttLabels = {local:"Whisper lokal",deepgram:"Deepgram Nova-3",elevenlabs:"ElevenLabs Scribe v3"};
const sttConfigured = p => !!(health.stt_providers?.[p]?.configured ?? (p==="local" && health.asr_available));
const backupStt = p => p==="deepgram" ? "elevenlabs" : p==="elevenlabs" ? "deepgram" : null;
let sttInitialized = false;
function syncSttControls(){
  const ids=["ai","auto"];
  if(!sttInitialized && health.ok){
    const recommended=health.stt_default_provider||"local";
    const chosen=Object.hasOwn(sttLabels,recommended)?recommended:"local";
    ids.forEach(k=>{$(k+"Provider").value=chosen;});
    sttInitialized=true;
  }
  for(const k of ids){
    const provider=$(k+"Provider"), model=$(k+"Model"), fallback=$(k+"ProviderFallback");
    const mode=$("autoTranscript").value;
    const bypass=k==="auto" && (mode==="provided" || mode==="audio" || (mode==="auto" && state.captions.length>0));
    const value=provider.value, cloud=value!=="local", backup=backupStt(value);
    // Unconfigured providers remain selectable so their setup status is visible.
    for(const option of provider.options){
      option.textContent=sttLabels[option.value]+(sttConfigured(option.value)?" · terkonfigurasi":" · belum tersedia");
    }
    provider.disabled=bypass || !health.ffmpeg;
    model.disabled=bypass || cloud || !health.ffmpeg;
    fallback.disabled=bypass || !cloud || !sttConfigured(value) || !sttConfigured(backup);
    if(!cloud || !sttConfigured(backup)) fallback.checked=false;
    const availability=["deepgram","elevenlabs"].map(p=>sttLabels[p]+": "+(sttConfigured(p)?"key tersedia":"belum dikonfigurasi")).join(" · ");
    const msg=bypass ? (mode==="audio"?"Tidak ada audio yang dikirim ke layanan STT.":"Memakai subtitle yang sudah ada; tidak memanggil STT.")
      : !health.ffmpeg ? "Jalankan server Klipin untuk transkripsi AI."
      : !sttConfigured(value) ? sttLabels[value]+" belum tersedia. Atur API key di environment server atau gunakan SRT."
      : cloud ? "Audio saja akan dikirim ke "+sttLabels[value]+(fallback.checked?" atau "+sttLabels[backup]:"")+". Permintaan dapat menggunakan kuota/kredit API."
      : "Whisper berjalan lokal; model dapat diunduh pada penggunaan pertama.";
    $(k==="ai"?"asrStatus":"autoSttStatus").textContent=msg+" "+availability;
  }
}
for (const id of ["aiProvider","aiProviderFallback","autoProvider","autoProviderFallback","autoTranscript"]) {
  $(id).addEventListener("change",()=>{syncSttControls(); $("transcribeAI").disabled=!valid()||!health.ffmpeg||!sttConfigured($("aiProvider").value)||jobBusy;});
}
function updateActions() {
  const ready = valid();
  for (const id of [
    "openExport",
    "startTime",
    "endTime",
    "seekBar",
    "timelinePlay",
    "playPreview",
  ])
    $(id).disabled = !ready;
  $("findMoments").disabled = !ready || !state.captions.length;
  $("autoAnalyze").disabled =
    !ready || jobBusy || !health.auto_pipeline || !health.ffmpeg;
  $("autoAnalyze").title = health.auto_pipeline
    ? "Cut, framing, motion, dan render otomatis"
    : "Jalankan Klipin v0.5 melalui mesin lokal";
  $("autoFrame").disabled =
    !ready || !health.vision_available || jobBusy || state.fit === "contain";
  $("batchExport").disabled =
    !ready || !health.ffmpeg || !selected.size || jobBusy;
  $("batchExport").textContent = selected.size
    ? `Ekspor ${selected.size} klip (ZIP)`
    : "Ekspor batch";
  $("audioWaveform").disabled = !ready || !health.ffmpeg || jobBusy;
  $("exportMp4").disabled = !ready || !health.ffmpeg || jobBusy;
  syncSttControls();
  $("transcribeAI").disabled = !ready || !health.ffmpeg || !sttConfigured($("aiProvider").value) || jobBusy;
  $("exportWebm").disabled = !ready || jobBusy;
  $("exportSrt").disabled = !state.captions.length;
  $("mp4Availability").textContent = health.ffmpeg
    ? "Render FFmpeg lokal (H.264)"
    : "Jalankan paket mesin lokal Klipin";

}
function sync() {
  const d = Math.max(0, state.end - state.start);
  $("startTime").value = state.start
    .toFixed(2)
    .replace(/0+$/, "")
    .replace(/\.$/, "");
  $("endTime").value = state.end
    .toFixed(2)
    .replace(/0+$/, "")
    .replace(/\.$/, "");
  $("startTime").max = sourceDuration;
  $("endTime").max = sourceDuration;
  $("seekBar").max = sourceDuration || 100;
  $("timelineDuration").textContent = formatTime(sourceDuration);
  $("clipDuration").textContent = `${Math.round(d * 10) / 10} dtk`;
  $("timelineSelected").textContent = valid()
    ? `${formatTime(state.start)}—${formatTime(state.end)} · ${Math.round(d)} dtk`
    : "Belum ada rentang";
  $("fileName").textContent = sourceName || "Belum ada video";
  $("sourceMeta").textContent = sourceDuration
    ? `${video.videoWidth} × ${video.videoHeight} · ${formatTime(sourceDuration)}`
    : "Impor file dari perangkat";
  $("clipTitle").value = state.title;
  $("openingToggle").checked = state.openingEnabled;
  $("brandInput").value = state.brand;
  $("fitMode").value = state.fit;
  $("cropX").value = Math.round(state.cropX * 100);
  $("cropX").disabled = state.fit === "contain";
  $("cropValue").textContent = Math.round(state.cropX * 100) + "%";
  $("cropY").value=Math.round(state.cropY*100);
  $("cropY").disabled=state.fit==="contain";
  $("cropYValue").textContent=$("cropY").value+"%";
  $("zoom").value=Math.round(state.zoom*100); $("zoom").disabled=state.fit==="contain"; $("zoomValue").textContent=$("zoom").value+"%";
  $("editKeyframes").disabled=!valid()||state.fit==="contain";
  $("captionGroup").value=state.captionGroup;
  $("captionPosition").value=state.captionPosition;
  $("renderProfile").value=state.renderProfile;
  $("deliveryPackage").checked=state.deliveryPackage!==false;
  $("safeGuide").hidden=!$("showSafeGuide").checked || state.aspect!=="9:16";
  const preset=readPreset();$("applyPreset").disabled=!preset;
  $("presetStatus").textContent=preset?"Preset "+(preset.brand||"tanpa label")+" · lokal":"Preset pribadi disimpan hanya di browser ini.";
  $("trackingStatus").textContent = state.cropKeyframes.length
    ? `${state.cropKeyframes.length} keyframe · ${state.trackingInfo?.manualEdited ? "dikoreksi manual" : state.trackingInfo?.active_speaker_samples ? "speaker AV (estimasi)" : "kontinuitas wajah"}`
    : health.vision_available
      ? "Crop manual · framing opsional"
      : "Crop manual · OpenCV opsional di laptop";
  $("captionsToggle").checked = state.captionsEnabled;
  $("wordHighlight").checked = state.wordHighlight !== false;
  $("motionToggle").checked = state.motionEnabled;
  $("transcriptStatus").textContent = state.captions.length
    ? `${state.captions.length} subtitle${state.captions.some((c) => c.words?.length) ? " · timing kata" : ""}${state.captions.some(c=>c.speaker)?" · "+new Set(state.captions.map(c=>c.speaker).filter(Boolean)).size+" pembicara (audio)":""}`
    : "Belum ada transkrip";
  $("motionCount").textContent =
    `${state.motionCards.length} kartu · ${state.broll.length} B-roll`;
  $("resolutionSelect").value = String(state.width);
  $("resolutionLabel").textContent = `${state.width}p`;
  $("aspectLabel").textContent = state.aspect;
  $("aspectHelp").textContent = {
    "9:16": "Reels, TikTok, dan YouTube Shorts",
    "1:1": "Feed persegi",
    "16:9": "Video landscape",
  }[state.aspect];
  $("previewScreen").style.aspectRatio = state.aspect.replace(":", " / ");
  $("previewScreen").style.maxWidth =
    state.aspect === "9:16" ? "273px" : "100%";
  all("[data-aspect]").forEach((b) => {
    const on = b.dataset.aspect === state.aspect;
    b.classList.toggle("active", on);
    b.setAttribute("aria-pressed", on);
  });
  all("[data-theme]").forEach((b) => {
    const on = b.dataset.theme === state.theme;
    b.classList.toggle("active", on);
    b.setAttribute("aria-pressed", on);
  });
  all("[data-duration]").forEach((b) =>
    b.classList.toggle("active", Number(b.dataset.duration) === target),
  );
  $("uploadEmpty").hidden = !!sourceDuration;
  video.hidden = !sourceDuration;
  canvas.hidden = !sourceDuration;
  $("previewEmpty").hidden = !!sourceDuration;
  updateActions();
  tracks();
}
function setupSource(file, { demo = false } = {}) {
  if (jobBusy) {
    toast("Tunggu proses saat ini selesai.", "error");
    return;
  }
  video.pause();
  previewPlaying = false;
  if (sourceUrl) URL.revokeObjectURL(sourceUrl);
  source = file;
  pendingAuto=null;
  sourceUrl = URL.createObjectURL(file);
  sourceDuration = 0;
  waveform = null;
  mediaId = null;
  sourceName = file.name || "video.mp4";
  sourceSize = file.size;
  state = fresh();
  moments = [];
  showAutoResult(null);
  selected.clear();
  activeMoment = null;
  projectId = null;
  $("demoFlag").hidden = !demo;
  video.src = sourceUrl;
  video.load();
  sync();
  momentList();
}
video.addEventListener("loadedmetadata", () => {
  if (!Number.isFinite(video.duration) || video.duration <= 0) {
    toast("Durasi video tidak terbaca. Coba MP4 H.264.", "error");
    return;
  }
  sourceDuration = video.duration;
  state.start = 0;
  state.end = Math.min(target, sourceDuration);
  if (pendingProject) {
    const p = pendingProject;
    pendingProject = null;
    try {
      applyProject(p, true);
    } catch (e) {
      toast(e.message, "error");
    }
  }
  if(pendingAuto){
    const restored=pendingAuto;pendingAuto=null;
    applyAutoResult(restored.result,restored.settings);
  }
  sync();
  seek(state.start);
});
video.addEventListener("loadeddata", () => renderer.render());
video.addEventListener("seeked", updatePlayhead);
video.addEventListener("timeupdate", () => {
  if (previewPlaying && video.currentTime >= state.end - 0.025) {
    video.pause();
    seek(state.end);
  }
  updatePlayhead();
});
video.addEventListener("play", () => {
  setPlayIcon("playPreview", true);
  setPlayIcon("timelinePlay", true);
  renderer.start();
});
video.addEventListener("pause", () => {
  setPlayIcon("playPreview", false);
  setPlayIcon("timelinePlay", false);
  renderer.stop();
  renderer.render();
});
video.addEventListener("error", () => {
  sourceDuration = 0;
  sync();
  toast(
    "Format video tidak bisa diputar oleh browser ini. Coba MP4 H.264.",
    "error",
  );
});
function togglePlayback(clip = true) {
  if (!valid()) return;
  if (!video.paused) {
    video.pause();
    return;
  }
  previewPlaying = clip;
  if (
    clip &&
    (video.currentTime < state.start || video.currentTime >= state.end - 0.05)
  )
    seek(state.start);
  video
    .play()
    .catch(() =>
      toast(
        "Browser menolak playback. Coba klik kontrol video sumber.",
        "error",
      ),
    );
}
$("playPreview").onclick = () => togglePlayback(true);
$("timelinePlay").onclick = () => togglePlayback(false);
$("seekBar").oninput = (e) => seek(Number(e.target.value));
for (const id of ["videoTrack", "captionTrack", "motionTrack", "audioTrack"])
  $(id).onclick = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    seek(((e.clientX - r.left) / r.width) * sourceDuration);
  };
$("startTime").onchange = () =>
  setRange(Number($("startTime").value), state.end);
$("endTime").onchange = () =>
  setRange(state.start, Number($("endTime").value), false);
all("[data-duration]").forEach(
  (b) =>
    (b.onclick = () => {
      target = Number(b.dataset.duration);
      setRange(state.start, state.start + target, false);
      if (state.captions.length) recommend();
    }),
);
all("[data-aspect]").forEach(
  (b) =>
    (b.onclick = () => {
      state.aspect = b.dataset.aspect;
      state.zoom = 1;
      state.cropKeyframes = [];
      state.trackingInfo = null;
      momentList();
      sync();
    }),
);
all("[data-theme]").forEach(
  (b) =>
    (b.onclick = () => {
      state.theme = b.dataset.theme;
      sync();
    }),
);
$("fitMode").onchange = () => {
  state.fit = $("fitMode").value;
  state.zoom = 1;
  state.cropKeyframes = [];
  state.trackingInfo = null;
  sync();
};
$("cropX").oninput = () => {
  state.cropX = Number($("cropX").value) / 100;
  state.cropKeyframes = [];
  state.trackingInfo = null;
  tracks();
  $("cropValue").textContent = $("cropX").value + "%";
  $("trackingStatus").textContent = "Crop manual";
  renderer.render();
};
$("cropY").oninput=()=>{
  state.cropY=Number($("cropY").value)/100;state.cropKeyframes=[];state.trackingInfo=null;
  $("cropYValue").textContent=$("cropY").value+"%";$("trackingStatus").textContent="Crop manual";tracks();renderer.render();
};
$("zoom").oninput=()=>{state.zoom=Number($("zoom").value)/100;state.cropKeyframes=[];state.trackingInfo=null; $("zoomValue").textContent=$("zoom").value+"%"; $("trackingStatus").textContent="Zoom manual";tracks();renderer.render();};
$("captionGroup").onchange=()=>{state.captionGroup=$("captionGroup").value;renderer.render();};
$("captionPosition").onchange=()=>{state.captionPosition=$("captionPosition").value;renderer.render();};
$("showSafeGuide").onchange=()=>sync();
$("renderProfile").onchange=()=>{state.renderProfile=$("renderProfile").value;};
$("deliveryPackage").onchange=()=>{state.deliveryPackage=$("deliveryPackage").checked;};
$("savePreset").onclick=()=>{
  try{localStorage.setItem(presetKey,JSON.stringify({podcastPreset:state.podcastPreset,brand:state.brand,theme:state.theme,aspect:state.aspect,width:state.width,captionGroup:state.captionGroup,captionPosition:state.captionPosition,renderProfile:state.renderProfile,deliveryPackage:state.deliveryPackage,graphicsMode:state.graphicsMode,framingMode:state.framingMode}));sync();toast("Preset pribadi tersimpan. Akan dipakai pada proyek baru.","success");}
  catch{toast("Preset gagal disimpan di browser.","error");}
};
$("applyPreset").onclick=()=>{
  const preset=readPreset();if(!preset)return;
  if(preset.aspect!==state.aspect){state.cropKeyframes=[];state.trackingInfo=null;state.zoom=1;}
  Object.assign(state,preset);sync();toast("Preset pribadi diterapkan.","success");
};
function openKeyframes(time=video.currentTime){
  if(!valid()||state.fit==="contain")return;
  const t=clamp(time,state.start,state.end);
  $("keyframeTime").value=t.toFixed(2);$("keyframeTime").min=state.start;$("keyframeTime").max=state.end;
  $("keyframeX").value=Math.round(cropAt(state.cropKeyframes,t,state.cropX)*100);
  $("keyframeY").value=Math.round(cropAt(state.cropKeyframes,t,state.cropY,"y")*100);
  refreshKeyframes();dialog("keyframeDialog");
}
function refreshKeyframes(){
  $("keyframeXValue").textContent=$("keyframeX").value+"%";$("keyframeYValue").textContent=$("keyframeY").value+"%";
  $("keyframeCount").textContent=state.cropKeyframes.length+"/60 keyframe · waktu video sumber";
  const rows=$("keyframeRows");rows.replaceChildren();
  if(!state.cropKeyframes.length)rows.append(el("span","setting-help","Belum ada keyframe. Tambahkan posisi pada waktu editor."));
  for(const point of state.cropKeyframes){
    const row=el("div","keyframe-row"),b=el("button","button secondary",formatTime(point.time,true)+" · X "+Math.round(point.x*100)+"% · Y "+Math.round((point.y??.5)*100)+"%"),del=el("button","button secondary","Hapus");
    b.type=del.type="button";b.onclick=()=>{openKeyframes(point.time);video.currentTime=point.time;};del.setAttribute("aria-label","Hapus keyframe "+formatTime(point.time,true));del.onclick=()=>{state.cropKeyframes=state.cropKeyframes.filter(p=>p!==point);markCropEdited();};row.append(b,del);rows.append(row);
  }
}
function markCropEdited(){state.trackingInfo={...(state.trackingInfo||{}),manualEdited:true};saveMomentPlan();sync();refreshKeyframes();}
$("editKeyframes").onclick=()=>openKeyframes();
$("keyframeX").oninput=$("keyframeY").oninput=refreshKeyframes;
$("keyframeSeek").onclick=()=>{video.pause();video.currentTime=clamp(Number($("keyframeTime").value)||0,state.start,state.end);};
$("upsertKeyframe").onclick=()=>{
  const time=Number($("keyframeTime").value);if(!Number.isFinite(time)||time<state.start||time>state.end){toast("Waktu keyframe harus dalam rentang klip.","error");return;}
  const p={time:Math.round(time*1000)/1000,x:Number($("keyframeX").value)/100,y:Number($("keyframeY").value)/100};
  const idx=state.cropKeyframes.findIndex(q=>Math.abs(q.time-p.time)<=.015);
  if(idx<0&&state.cropKeyframes.length>=60){toast("Maksimum 60 keyframe.","error");return;}
  if(idx>=0)state.cropKeyframes[idx]=p;else state.cropKeyframes.push(p);
  state.cropKeyframes.sort((a,b)=>a.time-b.time);markCropEdited();video.currentTime=p.time;toast("Keyframe crop diterapkan.","success");
};
$("clearKeyframes").onclick=()=>{state.cropKeyframes=[];state.trackingInfo=null;saveMomentPlan();sync();refreshKeyframes();};
$("captionsToggle").onchange = () => {
  state.captionsEnabled = $("captionsToggle").checked;
  sync();
};
$("motionToggle").onchange = () => {
  state.motionEnabled = $("motionToggle").checked;
  sync();
};
$("wordHighlight").onchange = () => {
  state.wordHighlight = $("wordHighlight").checked;
  renderer.render();
};
$("openingToggle").onchange = () => {
  state.openingEnabled = $("openingToggle").checked;
  sync();
};
$("clipTitle").oninput = () => {
  state.title = $("clipTitle").value;
  renderer.render();
};
$("brandInput").oninput = () => {
  state.brand = $("brandInput").value;
  renderer.render();
};
$("resolutionSelect").onchange = () => {
  state.width = Number($("resolutionSelect").value);
  sync();
};
$("videoInput").onchange = (e) => {
  const f = e.target.files[0];
  if (f) setupSource(f);
  e.target.value = "";
};
$("chooseVideo").onclick = (e) => {
  e.stopPropagation();
  $("videoInput").click();
};
$("changeVideo").onclick = () => dialog("sourceDialog");
$("sourceChoose").onclick = () => {
  close("sourceDialog");
  $("videoInput").click();
};
const dz = $("dropZone");
dz.onclick = (e) => {
  if (e.target === video || e.target.closest("button") || sourceDuration)
    return;
  $("videoInput").click();
};
dz.onkeydown = (e) => {
  if (e.target === dz && ["Enter", " "].includes(e.key)) {
    e.preventDefault();
    $("videoInput").click();
  }
};
dz.ondragover = (e) => {
  e.preventDefault();
  dz.classList.add("drag-over");
};
dz.ondragleave = () => dz.classList.remove("drag-over");
dz.ondrop = (e) => {
  e.preventDefault();
  dz.classList.remove("drag-over");
  const f = e.dataTransfer.files[0];
  if (f) setupSource(f);
};
$("loadDemo").onclick = async (e) => {
  e.stopPropagation();
  try {
    const [v, s] = await Promise.all([
      fetch("./demo.mp4"),
      fetch("./demo.srt"),
    ]);
    if (!v.ok || !s.ok) throw new Error("Demo tidak ditemukan.");
    const file = new File([await v.blob()], "klipin-demo.mp4", {
      type: "video/mp4",
    });
    let cues = parseSRT(await s.text());
    setupSource(file, { demo: true });
    video.addEventListener(
      "loadedmetadata",
      () => {
        state.captions = cues;
        state.motionCards = motionFromCues(cues);
        state.title = "Satu video, banyak cerita";
        sync();
        recommend();
      },
      { once: true },
    );
  } catch (e) {
    toast(e.message, "error");
  }
};
$("loadUrl").onclick = async () => {
  if (!$("urlPermission").checked) {
    toast("Konfirmasi hak penggunaan video terlebih dahulu.", "error");
    return;
  }
  let u;
  try {
    u = new URL($("videoUrl").value);
    if (u.protocol !== "https:" || !/\.(mp4|webm|mov|m4v)$/i.test(u.pathname))
      throw new Error();
  } catch {
    toast(
      "Masukkan URL HTTPS langsung ke file MP4 atau WebM. Link halaman YouTube bukan file video.",
      "error",
    );
    return;
  }
  const btn = $("loadUrl");
  btn.disabled = true;
  btn.textContent = "Mengimpor…";
  try {
    const res = await fetch(u, {
      credentials: "omit",
      referrerPolicy: "no-referrer",
    });
    if (!res.ok) throw new Error("File tidak dapat diakses.");
    const length = Number(res.headers.get("content-length"));
    if (length > 300 * 1024 * 1024)
      throw new Error(
        "Impor link dibatasi 300 MB. Unduh file dan impor lokal.",
      );
    const reader = res.body?.getReader();
    if (!reader) throw new Error("Browser tidak mendukung streaming file.");
    const chunks = [];
    let bytes = 0;
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      bytes += value.length;
      if (bytes > 300 * 1024 * 1024) {
        await reader.cancel();
        throw new Error("File melebihi batas 300 MB.");
      }
      chunks.push(value);
    }
    setupSource(
      new File(chunks, u.pathname.split("/").pop(), {
        type: res.headers.get("content-type") || "video/mp4",
      }),
    );
    close("sourceDialog");
  } catch (e) {
    toast(
      "Impor link gagal: izin CORS atau file tidak tersedia. Gunakan file lokal.",
      "error",
    );
  } finally {
    btn.disabled = false;
    btn.textContent = "Impor link file";
  }
};
function recommend() {
  showAutoResult(null);
  moments = proposeClips(state.captions, sourceDuration, target, 8);
  selected = new Set(moments.map((c) => c.id));
  activeMoment = null;
  momentList();
}
$("findMoments").onclick = recommend;
$("openTranscript").onclick = () => {
  $("srtText").value = toSRT(state.captions);
  $("transcriptCount").textContent = `${state.captions.length} baris subtitle`;
  $("transcriptError").hidden = true;
  dialog("transcriptDialog");
};
$("importSrt").onclick = () => $("srtInput").click();
$("srtInput").onchange = async (e) => {
  const f = e.target.files[0];
  if (f) {
    if (f.size > 2_000_000) {
      toast("File subtitle maksimal 2 MB.", "error");
      return;
    }
    $("srtText").value = await f.text();
  }
  e.target.value = "";
};
$("applyTranscript").onclick = () => {
  try {
    const prior = new Map(
      state.captions.map((c) => [`${c.start}|${c.end}|${c.text}`, c]),
    );
    const cues = parseSRT($("srtText").value)
      .slice(0, 5000)
      .map((c) => prior.get(`${c.start}|${c.end}|${c.text}`) || c);
    state.captions = cues;
    state.motionCards = motionFromCues(cues);
    sync();
    recommend();
    close("transcriptDialog");
    toast("Subtitle diterapkan.", "success");
  } catch (e) {
    $("transcriptError").hidden = false;
    $("transcriptError").textContent = e.message;
  }
};
async function api(url, options = {}) {
  const r = await fetch(url, { ...options, cache: "no-store" });
  if (!r.headers.get("content-type")?.includes("application/json"))
    throw Error("Mesin lokal tidak tersedia atau respons tidak valid.");
  const d = await r.json();
  if (!r.ok)
    throw Error(
      typeof d.detail === "string"
        ? d.detail
        : d.detail?.[0]?.msg || "Permintaan gagal.",
    );
  return d;
}
const json = (body) => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});
async function ensureMedia() {
  if (mediaId) return mediaId;
  if (!source) throw Error("Impor video dahulu.");
  const form = new FormData();
  form.append("file", source, sourceName);
  progress(0, "Menyalin video ke mesin lokal");
  mediaId = (await api("/api/upload", { method: "POST", body: form })).id;
  return mediaId;
}
function progress(value, message) {
  $("progressBar").value = clamp(value, 0, 1);
  $("progressPercent").textContent = Math.round(value * 100) + "%";
  $("progressMessage").textContent = message;
}
function startTask(title, browser = false) {
  if (jobBusy) throw Error("Tunggu proses yang sedang berjalan.");
  jobBusy = true;
  updateActions();
  video.pause();
  exportAbort = browser ? new AbortController() : null;
  currentJobId=null;$("stopLocalJob").hidden=true;
  $("progressTitle").textContent = title;
  $("cancelTask").textContent = browser
    ? "Batalkan"
    : "Tutup (proses tetap jalan)";
  close("exportDialog");
  close("transcriptDialog");
  progress(0, "Menyiapkan proses");
  dialog("progressDialog");
}
function endTask() {
  jobBusy = false;
  exportAbort = null;
  currentJobId=null;$("stopLocalJob").hidden=true;
  close("progressDialog");
  refreshJobBadge();
  updateActions();
}
$("cancelTask").onclick = () => {
  if (exportAbort) exportAbort.abort();
  else close("progressDialog");
};
$("progressDialog").addEventListener("cancel", (e) => {
  if (exportAbort) {
    e.preventDefault();
    exportAbort.abort();
  }
});
$("stopLocalJob").onclick=async()=>{
  if(!currentJobId)return;
  try{await api("/api/jobs/"+currentJobId+"/cancel",{method:"POST"});$("stopLocalJob").disabled=true;progress($("progressBar").value,"Membatalkan proses…");}
  catch(e){toast(e.message,"error");}
};
async function poll(id) {
  currentJobId=id;$("stopLocalJob").hidden=!localReady();$("stopLocalJob").disabled=false;
  const deadline = Date.now() + 60 * 60 * 1000;
  while (Date.now() < deadline) {
    const j = await api("/api/jobs/" + id);
    progress(j.progress / 100, j.message);
    if (j.status === "done") return j.result;
    if (["error","interrupted","cancelled"].includes(j.status)) throw Error(j.message+" · lihat Antrean untuk melanjutkan.");
    $("stopLocalJob").disabled=j.status==="cancelling";
    await new Promise((r) => setTimeout(r, 800));
  }
  throw Error("Batas waktu menunggu proses tercapai.");
}
async function task(title, fn, browser = false) {
  try {
    startTask(title, browser);
    try {
      await fn(exportAbort?.signal);
    } finally {
      endTask();
    }
  } catch (e) {
    toast(
      e.name === "AbortError" ? "Ekspor dibatalkan." : e.message,
      e.name === "AbortError" ? "info" : "error",
    );
  }
}
$("audioWaveform").onclick = () =>
  task("Membaca sinyal audio", async () => {
    const id = await ensureMedia();
    progress(0.25, "Menganalisis sampel audio lokal");
    waveform = await api("/api/waveform/" + id);
    tracks();
    toast(
      waveform.has_audio
        ? "Waveform audio dibuat."
        : "Video tidak memiliki audio.",
      "success",
    );
  });
async function transcribe() {
  const id = await ensureMedia();
  const j = await api(
    "/api/transcribe/" + id,
    json({ language: $("aiLanguage").value, model: $("aiModel").value, provider:$("aiProvider").value, providerFallback:$("aiProviderFallback").checked && !$("aiProviderFallback").disabled }),
  );
  const res = await poll(j.job_id);
  if(!res.segments?.length){
    toast((sttLabels[res.provider]||"Whisper")+": tidak ada ucapan terdeteksi. Subtitle lama dipertahankan.","info");
    return;
  }
  state.captions = res.segments;
  state.motionCards = motionFromCues(state.captions);
  sync();
  recommend();
  const label=sttLabels[res.provider] || "Whisper";
  toast(state.captions.length ? `${label}: ${state.captions.length} bagian transkrip dibuat.` : `${label}: tidak ada ucapan terdeteksi.`, state.captions.length?"success":"info");
  if(res.warnings?.length) toast(res.warnings.join(" "), "info");
}
async function rank() {
  if (!health.semantic_configured || !moments.length) return;
  const candidates = moments.map((c) => ({
    ...c,
    text: state.captions
      .filter((x) => x.end > c.start && x.start < c.end)
      .map((x) => x.text)
      .join(" ")
      .slice(0, 6000),
  }));
  const j = await api("/api/rank", json({ candidates }));
  const res = await poll(j.job_id);
  moments = res.clips;
  selected = new Set(moments.map((c) => c.id));
  momentList();
  toast("Usulan dinilai oleh model lokal.", "success");
}
$("transcribeAI").onclick = () => task("Transkripsi AI", transcribe);
function syncDirectorControls(){
  const enabled=health.hermes?.configured===true;
  const select=$("autoRankMode");
  select.querySelector('option[value="hermes"]').disabled=!enabled;
  if(select.value==="hermes"&&!enabled) select.value="editorial";
  $("directorBadge").textContent=enabled?"Dikonfigurasi · belum diuji":"Belum dikonfigurasi";
  $("directorBadge").classList.toggle("ready",enabled);
  $("directorStatus").textContent=select.value==="hermes"
    ? "Memilih Hermes mengizinkan kutipan kandidat transkrip dan topik dikirim ke provider LLM. Model utama/cadangan diatur pada profil Hermes; biaya/kuota mungkin berlaku. Jika gagal, editorial lokal dipakai. Video dan audio tidak dikirim oleh Director."
    : enabled ? "Pilih Hermes Director untuk memakai rute eksternal. Seleksi lokal tidak mengirim kutipan ke Hermes."
    : "Atur profil klipin-director dan key server sesuai docs/HERMES-DIRECTOR.md. Seleksi lokal tetap tersedia.";
}
$("autoRankMode").addEventListener("change",syncDirectorControls);
function selectedPodcast() {
  return validPodcast(document.querySelector('input[name="podcastPreset"]:checked')?.value);
}
function syncPodcast() {
  const preset = selectedPodcast();
  $("autoGraphics").disabled = preset === "clean";
  $("autoGraphics").checked = preset !== "clean";
  $("autoGraphicsMode").value = preset === "hybrid" ? "compact" : "cinematic";
  $("autoGraphicsMode").disabled = preset !== "cinematic";
  $("motionHint").textContent = {
    clean: "Clean Podcast tidak memakai grafik.",
    cinematic: "Angka, kutipan, langkah dan ilustrasi topik dari transkrip.",
    hybrid: "Maksimal dua grafik angka, hingga 15% durasi klip.",
  }[preset];
}
for (const option of all('input[name="podcastPreset"]')) option.onchange = syncPodcast;
$("autoAnalyze").onclick = () => {
  $("autoDuration").value = String(
    [15, 30, 45, 60, 90].includes(target) ? target : 30,
  );
  $("autoResolution").value = String(state.width);
  $("autoProfile").value=state.renderProfile;
  $("autoDelivery").checked=state.deliveryPackage!==false;
  $("autoFramingMode").value=state.framingMode; $("autoGraphicsMode").value=state.graphicsMode;
  $("autoTrack").checked = health.vision_available;
  $("autoTrack").disabled = !health.vision_available;
  for (const option of all('input[name="podcastPreset"]'))
    option.checked = option.value === validPodcast(state.podcastPreset);
  $("autoTitle").checked = true;
  syncPodcast();
  $("autoRankMode").querySelector('option[value="ollama"]').disabled = !health.semantic_configured;
  if ($("autoRankMode").value === "ollama" && !health.semantic_configured) $("autoRankMode").value = "smart";
  syncSttControls();
  syncDirectorControls();
  $("autoRuntime").textContent =
    `Landmark: ${health.landmark_available ? "paket neural siap (model ±3,7 MB)" : health.vision_available ? "Haar ringan" : "belum terpasang"} · embedding multilingual: ${health.embedding_supported ? "paket siap; unduhan model pertama ±127 MB" : "fallback editorial"}. Active speaker visual adalah estimasi; speaker ID dari STT tidak mengidentifikasi wajah.`;
  $("autoFormat").textContent = `Format ${state.aspect}`;
  dialog("autoDialog");
};
$("startAuto").onclick = () => {
  const mode = $("autoTranscript").value;
  if (mode === "provided" && !state.captions.length) {
    toast("Impor SRT dahulu atau pilih transkripsi AI.", "error");
    return;
  }
  const needsStt=mode==="fresh" || (mode==="auto" && !state.captions.length);
  if(needsStt && $("autoProvider").value!=="local" && !sttConfigured($("autoProvider").value)){
    toast("Provider cloud belum dikonfigurasi. Atur API key server atau pilih mode lain.","error");
    return;
  }
  if($("autoRankMode").value==="hermes" && health.hermes?.configured!==true){
    toast("Hermes belum dikonfigurasi. Pilih seleksi lokal atau atur profil server.","error");
    return;
  }
  const settings = {
    transcriptMode: mode,
    provider: $("autoProvider").value,
    providerFallback: $("autoProviderFallback").checked && !$("autoProviderFallback").disabled,
    rankingMode: $("autoRankMode").value,
    framingMode: $("autoFramingMode").value,
    graphicsMode: $("autoGraphicsMode").value,
    focus: $("autoFocus").value.trim(),
    captionGroup: state.captionGroup,
    captionPosition: state.captionPosition,
    renderProfile: $("autoProfile").value,
    deliveryPackage: $("autoDelivery").checked,
    captions: mode === "audio" || mode === "fresh" ? [] : state.captions,
    language: $("autoLanguage").value,
    model: $("autoModel").value,
    targetDuration: Number($("autoDuration").value),
    maxClips: Number($("autoCount").value),
    width: Number($("autoResolution").value),
    aspect: state.aspect,
    theme: state.theme,
    faceTracking: $("autoTrack").checked,
    smartZoom: $("autoZoom").checked,
    motionEnabled: $("autoGraphics").checked,
    captionsEnabled: state.captionsEnabled,
    wordHighlight: state.wordHighlight,
    allowFallback: $("autoFallback").checked,
    render: $("autoRender").checked,
    podcastPreset: selectedPodcast(),
    openingEnabled: $("autoTitle").checked,
    normalizeAudio: $("normalizeAudio").checked,
    brand: selectedPodcast() === "clean" ? "" : state.brand,
  };
  close("autoDialog");
  task("Auto clipping", async () => {
    const id = await ensureMedia();
    const j = await api("/api/auto/" + id, json(settings));
    const result = await poll(j.job_id);
    applyAutoResult(result,settings);
    toast(
      result.export
        ? `${moments.length} klip MP4 siap diunduh.`
        : `${moments.length} rencana klip siap diperiksa.`,
      "success",
    );
  });
};
function applyAutoResult(result,settings){
  state.captions=result.captions||[];
  state.podcastPreset=validPodcast(settings.podcastPreset);
  state.normalizeAudio=settings.normalizeAudio!==false;
  $("normalizeAudio").checked=state.normalizeAudio;
  state.motionEnabled=settings.motionEnabled;state.captionsEnabled=settings.captionsEnabled;
  state.wordHighlight=settings.wordHighlight;state.captionGroup=settings.captionGroup||"punch";
  state.captionPosition=settings.captionPosition||"standard";
  state.graphicsMode=settings.graphicsMode;state.framingMode=settings.framingMode;
  state.fit="cover";state.width=settings.width;state.aspect=settings.aspect;state.theme=settings.theme;
  state.brand=settings.brand;state.renderProfile=settings.renderProfile||"balanced";state.deliveryPackage=!!settings.deliveryPackage;
  target=settings.targetDuration;
  activeMoment=null;moments=result.clips.map(c=>({...c,automatic:true}));selected=new Set(moments.map(c=>c.id));
  showAutoResult(result);if(moments.length)activateMoment(moments[0]);else sync();
}
$("autoFrame").onclick = () =>
  task("Menganalisis framing", async () => {
    const id = await ensureMedia();
    const j = await api(
      "/api/track/" + id,
      json({ start: state.start, end: state.end, aspect: state.aspect, mode: state.framingMode }),
    );
    const result = await poll(j.job_id);
    state.zoom = 1;
    state.cropKeyframes = result.detections ? result.keyframes : [];
    state.trackingInfo = result;
    sync();
    toast(
      result.detections
        ? result.active_speaker_samples ? `Bukti speaker AV: ${result.active_speaker_samples}/${result.samples} sampel (estimasi).` : `Fallback wajah: ${result.detections}/${result.samples} sampel.`
        : "Tidak menemukan wajah yang sesuai. Crop manual tetap digunakan.",
      result.detections ? "success" : "info",
    );
  });
function layerInput(label, value, type, onChange) {
  const wrap = el("label", "", label),
    input = el("input");
  input.type = type;
  input.value = value;
  if (type === "number") {
    input.min = "0";
    input.max = sourceDuration || 7200;
    input.step = ".1";
  }
  input.onchange = () =>
    onChange(type === "number" ? Number(input.value) : input.value);
  wrap.append(input);
  return wrap;
}
function renderLayers(kind) {
  const motion = kind === "motion",
    rows = $(motion ? "motionRows" : "brollRows"),
    arr = motion ? state.motionCards : state.broll;
  rows.replaceChildren();
  if (!arr.length)
    rows.append(
      el(
        "p",
        "dialog-intro",
        motion
          ? "Belum ada kartu. Tambah kartu atau buat dari angka transkrip."
          : "Belum ada gambar sisipan.",
      ),
    );
  arr.forEach((item, i) => {
    const row = el("div", "layer-row");
    if (motion) {
      const a = layerInput("Label", item.label, "text", (v) => {
        item.label = v.slice(0, 70);
        sync();
      });
      a.classList.add("layer-wide");
      const b = layerInput("Isi", item.value, "text", (v) => {
        item.value = v.slice(0, 120);
        if (item.kind === "percentage") {
          const p = percentageValue(item.value);
          if (p !== null) item.metric = p;
          else item.kind = "metric";
        }
        if (item.kind === "steps") {
          const n = parseInt(item.value);
          if (n >= 1 && n <= 10) item.metric = n / 10;
          else item.kind = "metric";
        }
        sync();
      });
      b.classList.add("layer-wide");
      row.append(a, b);
      const style=el("label", "layer-wide", "Layout"), pick=el("select");
      for(const [value,label] of [["cinematic","Cinematic kinetic"],["editorial","Editorial cutaway"],["overlay","Overlay klasik"],["compact","Panel angka ringkas"]]){
        const option=el("option","",label);option.value=value;pick.append(option);
      }
      pick.value=item.layout || "overlay";pick.onchange=()=>{item.layout=pick.value;sync();};style.append(pick);row.append(style);
      if (item.kind === "comparison") {
        const second = layerInput(
          "Angka kedua",
          item.secondary || "",
          "text",
          (v) => {
            item.secondary = v.slice(0, 100);
            sync();
          },
        );
        second.classList.add("layer-wide");
        row.append(second);
      }
    } else if (item.data) {
      const image = el("img");
      image.src = item.data;
      image.alt = "B-roll " + (i + 1);
      row.append(image, el("strong", "", item.name || "Gambar sisipan"));
    } else row.append(el("p", "layer-wide", "Gambar perlu diimpor kembali."));
    const change = (key, v) => {
      const d = sourceDuration || 7200;
      v = clamp(v, 0, d);
      if (key === "start") item.start = Math.min(v, item.end - 0.1);
      else item.end = Math.max(v, item.start + 0.1);
      sync();
      renderLayers(kind);
    };
    row.append(
      layerInput("Mulai", item.start, "number", (v) => change("start", v)),
      layerInput("Selesai", item.end, "number", (v) => change("end", v)),
    );
    const del = el("button", "icon-button");
    del.type = "button";
    del.setAttribute("aria-label", "Hapus layer " + (i + 1));
    del.append(svg("trash"));
    del.onclick = () => {
      arr.splice(i, 1);
      renderLayers(kind);
      sync();
    };
    row.append(del);
    rows.append(row);
  });
}
$("editMotion").onclick = () => {
  renderLayers("motion");
  dialog("motionDialog");
};
$("addMotion").onclick = () => {
  if (!valid()) {
    toast("Impor video dahulu.", "error");
    return;
  }
  if (state.motionCards.length >= 100) {
    toast("Maksimum 100 kartu.", "error");
    return;
  }
  const t = clamp(
    video.currentTime,
    state.start,
    Math.max(state.start, state.end - 0.3),
  );
  state.motionCards.push({
    layout: state.graphicsMode,
    start: t,
    end: Math.min(state.end, t + 3),
    label: "POIN UTAMA",
    value: "Tulis pesanmu",
  });
  renderLayers("motion");
  sync();
};
$("autoMotion").onclick = () => {
  state.motionCards = motionFromCues(state.captions);
  renderLayers("motion");
  sync();
};
$("editBroll").onclick = () => {
  renderLayers("broll");
  dialog("brollDialog");
};
$("addBroll").onclick = () => {
  if (!valid()) {
    toast("Impor video terlebih dahulu.", "error");
    return;
  }
  if (state.broll.length >= 6) {
    toast("Maksimal 6 gambar per proyek.", "error");
    return;
  }
  $("brollInput").click();
};
$("brollInput").onchange = async (e) => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  try {
    const bitmap = await createImageBitmap(f);
    const c = document.createElement("canvas");
    const factor = Math.min(1, 1080 / Math.max(bitmap.width, bitmap.height));
    c.width = Math.round(bitmap.width * factor);
    c.height = Math.round(bitmap.height * factor);
    c.getContext("2d").drawImage(bitmap, 0, 0, c.width, c.height);
    bitmap.close();
    const data = c.toDataURL("image/jpeg", 0.8);
    if (data.length > 1_600_000) throw Error("Gambar terlalu besar.");
    const t = clamp(
      video.currentTime,
      state.start,
      Math.max(state.start, state.end - 0.3),
    );
    state.broll.push({
      name: f.name,
      data,
      start: t,
      end: Math.min(state.end, t + 3),
    });
    loadBroll(data)
      .decode()
      .then(() => renderer.render())
      .catch(() => {});
    renderLayers("broll");
    sync();
  } catch (e) {
    toast("Gambar tidak dapat dibaca. Gunakan JPEG, PNG, atau WebP.", "error");
  }
};
function motionFromCues(cues){return buildMotionCards(cues).map(c=>({...c,layout:c.kind==="quote"&&state.graphicsMode==="editorial"?"overlay":state.graphicsMode}));}
function renderSettings(clip = state) {
  return {
    ...state,
    ...clip,
    broll: state.broll.filter((b) => b.data),
    normalizeAudio: $("normalizeAudio").checked,
  };
}
$("openExport").onclick = () => {
  $("exportRange").textContent =
    `${formatTime(state.start)} — ${formatTime(state.end)}`;
  $("exportFormat").textContent = `${state.aspect} · ${state.width}p`;
  dialog("exportDialog");
};
$("exportWebm").onclick = () =>
  task(
    "Merender video browser",
    async (signal) => {
      const result = await exportVideo(video, renderSettings(), {
        signal,
        onProgress: (v) => progress(v, "Merender frame dan audio sumber"),
      });
      downloadBlob(result.blob, filename(result.extension));
      toast("Video selesai dibuat.", "success");
    },
    true,
  );
$("exportMp4").onclick = () =>
  task("Merender MP4 lokal", async () => {
    const id = await ensureMedia();
    const j = await api("/api/render/" + id, json(renderSettings()));
    const res = await poll(j.job_id);
    const link = el("a");
    link.href = res.url;
    link.download = res.filename;
    document.body.append(link);
    link.click();
    link.remove();
    toast("MP4 siap diunduh.", "success");
  });
$("exportSrt").onclick = () => {
  downloadText(toSRT(state.captions, state.start, state.end), filename("srt"));
  toast("Subtitle SRT dibuat.", "success");
};
$("batchExport").onclick = () =>
  task("Merender klip pilihan", async () => {
    const id = await ensureMedia();
    saveMomentPlan();
    const clips = moments
      .filter((c) => selected.has(c.id))
      .slice(0, 8)
      .map((c) =>
        renderSettings({
          start: c.start,
          end: c.end,
          title: c.automatic ? c.overlayTitle || "" : c.title.slice(0, 100),
          openingEnabled: c.automatic && !!c.openingEnabled,
          clipName: c.title.slice(0,150),
          groundedDelivery: !!c.automatic,
          cropKeyframes:
            activeMoment === c.id
              ? state.cropKeyframes
              : c.aspect === state.aspect
                ? c.cropKeyframes || []
                : [],
          cropX:
            c.aspect === state.aspect ? (c.cropX ?? state.cropX) : state.cropX,
          cropY: c.aspect === state.aspect ? (c.cropY ?? state.cropY) : state.cropY,
          zoom: c.aspect === state.aspect ? (c.zoom ?? 1) : 1,
          motionCards: c.automatic ? c.motionCards || [] : state.motionCards,
        }),
      );
    const j = await api("/api/batch/" + id, json({ clips,deliveryPackage:state.deliveryPackage!==false }));
    const res = await poll(j.job_id);
    const link = el("a");
    link.href = res.url;
    link.download = res.filename;
    document.body.append(link);
    link.click();
    link.remove();
    toast(`${res.count} MP4 siap dalam ZIP.`, "success");
  });
const key = "klipin-projects-v3"; // retain legacy drafts; write schema 7
function readProjects() {
  try {
    return JSON.parse(localStorage.getItem(key) || "[]");
  } catch {
    return [];
  }
}
function project(includeImages = false) {
  saveMomentPlan();
  return {
    schema: 7,
    activeMoment,
    id: projectId || crypto.randomUUID(),
    name: state.title || sourceName || "Proyek tanpa judul",
    source: { name: sourceName, size: sourceSize, duration: sourceDuration },
    state: {
      ...state,
      broll: state.broll.map((b) =>
        includeImages ? b : { name: b.name, start: b.start, end: b.end },
      ),
    },
    moments,
    selected: [...selected],
    target,
    updated: new Date().toISOString(),
  };
}
function countProjects() {
  $("projectCount").textContent = readProjects().length;
}
$("saveProject").onclick = async () => {
  if (!valid()) {toast("Impor video sebelum menyimpan proyek.", "error");return;}
  if(jobBusy){toast("Tunggu proses aktif selesai.","error");return;}
  const p=project(false);projectId=p.id;
  let browserSaved=false;
  try{
    const list=readProjects().filter(x=>x.id!==p.id);list.unshift(p);
    localStorage.setItem(key,JSON.stringify(list.slice(0,30)));countProjects();browserSaved=true;
  }catch{}
  if(localReady()){
    await task("Menyimpan draft lokal",async()=>{
      const id=await ensureMedia();
      await api("/api/library/projects",json({media_id:id,project:project(true)}));
      toast("Draft lengkap dan sumber tersimpan di Pustaka.","success");
    });
  }else toast(browserSaved?"Draft browser disimpan. B-roll perlu dipilih ulang; unduh JSON lengkap.":"Penyimpanan browser penuh. Unduh JSON proyek.",browserSaved?"success":"error");
};
$("exportProject").onclick = () => {
  downloadText(
    JSON.stringify(project(true), null, 2),
    slug() + ".klipin.json",
    "application/json",
  );
  toast("Pengaturan proyek diunduh.", "success");
};
function applyProject(p, sourceLoaded = false) {
  if (
    ![3, 4, 5, 6, 7].includes(p?.schema) ||
    !p.state ||
    !p.source ||
    !Array.isArray(p.state.captions) ||
    !Array.isArray(p.state.motionCards) ||
    !Array.isArray(p.state.broll)
  )
    throw Error("Format proyek tidak dikenal.");
  if (
    !sourceLoaded &&
    (!source ||
      sourceName !== p.source.name ||
      (p.source.size && sourceSize !== p.source.size))
  ) {
    pendingProject = p;
    close("projectsDialog");
    toast("Pilih kembali file sumber: " + p.source.name);
    $("videoInput").click();
    return;
  }
  if (
    sourceLoaded &&
    (sourceName !== p.source.name ||
      (p.source.size && sourceSize !== p.source.size))
  ) {
    toast("File sumber berbeda. Proyek tidak diterapkan.", "error");
    return;
  }
  state = { ...fresh(), ...p.state };
  state.podcastPreset=validPodcast(state.podcastPreset);
  state.openingEnabled=p.state.openingEnabled===true;
  state.title = String(state.title || "").slice(0, 100);
  state.brand = String(state.brand || "").slice(0, 32);
  state.fit = state.fit === "contain" ? "contain" : "cover";
  state.cropX = clamp(Number(state.cropX) || 0, 0, 1);
  state.cropY=clamp(Number.isFinite(Number(state.cropY))?Number(state.cropY):.5,0,1);
  state.zoom=clamp(Number(state.zoom)||1,1,1.25);
  state.captionPosition=p.schema<7?"standard":state.captionPosition==="safe"?"safe":"standard";
  state.renderProfile=["fast","balanced","quality"].includes(state.renderProfile)?state.renderProfile:"balanced";
  state.captionGroup=p.schema<6?"standard":state.captionGroup==="standard"?"standard":"punch";
  state.framingMode=["speaker","light","face"].includes(state.framingMode)?state.framingMode:"speaker";
  state.graphicsMode=["cinematic","editorial","overlay","compact"].includes(state.graphicsMode)?state.graphicsMode:"cinematic";
  state.aspect = ["9:16", "1:1", "16:9"].includes(state.aspect)
    ? state.aspect
    : "9:16";
  state.theme = ["studio", "bold", "clean"].includes(state.theme)
    ? state.theme
    : "studio";
  state.width = [360, 720, 1080].includes(state.width) ? state.width : 720;
  state.broll = state.broll
    .filter((b) => !b.data || /^data:image\/(jpeg|png);base64,/.test(b.data))
    .slice(0, 6);
  state.cropKeyframes = (
    Array.isArray(state.cropKeyframes) ? state.cropKeyframes : []
  )
    .filter(
      (x) =>
        Number.isFinite(x.time) && Number.isFinite(x.x) && x.x >= 0 && x.x <= 1,
    )
    .slice(0, 60);
  projectId = p.id;
  target = p.target || 30;
  moments = Array.isArray(p.moments) ? p.moments : [];
  activeMoment = moments.some((m) => m.id === p.activeMoment)
    ? p.activeMoment
    : null;
  showAutoResult(null);
  selected = new Set(p.selected || []);
  setRange(state.start, state.end, true, true);
  momentList();
  close("projectsDialog");
  toast("Proyek dibuka.", "success");
}
function projectList() {
  const list = $("projectsList");
  list.replaceChildren();
  const items = readProjects();
  if (!items.length)
    list.append(el("p", "dialog-intro", "Belum ada proyek tersimpan."));
  items.forEach((p) => {
    const row = el("div", "project-row"),
      open = el("button", "project-open");
    open.append(
      el("strong", "", p.name),
      el(
        "span",
        "",
        p.source.name + " · " + new Date(p.updated).toLocaleString("id-ID"),
      ),
    );
    open.onclick = () => {
      try {
        applyProject(p);
      } catch (e) {
        toast(e.message, "error");
      }
    };
    const del = el("button", "icon-button");
    del.append(svg("trash"));
    del.setAttribute("aria-label", "Hapus proyek " + p.name);
    del.onclick = () => {
      if(!confirm("Hapus draft browser ini? File video tidak ikut dihapus."))return;
      localStorage.setItem(
        key,
        JSON.stringify(readProjects().filter((x) => x.id !== p.id)),
      );
      projectList();
      countProjects();
    };
    row.append(open, del);
    list.append(row);
  });
}
$("navStudio").onclick = () => window.scrollTo({ top: 0, behavior: "smooth" });
$("navProjects").onclick = () => {
  projectList();
  dialog("projectsDialog");
};
$("navGuide").onclick = () => dialog("guideDialog");
$("engineGuide").onclick = () => dialog("guideDialog");
$("importProject").onclick = () => $("projectInput").click();
$("projectInput").onchange = async (e) => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  try {
    if (f.size > 15_000_000) throw Error("JSON terlalu besar.");
    applyProject(JSON.parse(await f.text()));
  } catch (e) {
    toast(e.message, "error");
  }
};
all("[data-close]").forEach((b) => (b.onclick = () => close(b.dataset.close)));
document.addEventListener("keydown", (e) => {
  if (
    e.repeat ||
    e.target.matches("input,textarea,select,button") ||
    document.querySelector("dialog[open]") ||
    !valid()
  )
    return;
  if (e.code === "Space") {
    e.preventDefault();
    togglePlayback(true);
  }
  if (e.key.toLowerCase() === "i")
    setRange(video.currentTime, state.end, false);
  if (e.key.toLowerCase() === "o")
    setRange(state.start, video.currentTime, false);
});
async function checkHealth() {
  try {
    health = await api("/api/health");
    if (!health.ok || health.mode !== "local") health = {};
  } catch {
    health = {};
  }
  $("modeLabel").replaceChildren(
    el("span", "status-light"),
    document.createTextNode(health.ffmpeg ? "Mesin lokal" : "Mode browser"),
  );
  if(hasControl()){try{const control=await api("/api/control");applyControlDefaults(control.settings);}catch{/* Existing workflow remains available. */}}
  refreshJobBadge();
  $("modeNote").textContent = health.ffmpeg
    ? `Mesin lokal aktif. MP4 siap · STT ${["local","deepgram","elevenlabs"].filter(sttConfigured).map(p=>sttLabels[p]).join(", ") || "opsional"} · Framing ${health.vision_available ? "terpasang" : "opsional"} · Embedding multilingual ${health.embedding_supported ? "paket siap" : "opsional"}.`
    : "Mode browser: trim, subtitle, motion dan ekspor video. Untuk AI lokal, tracking, MP4, dan batch jalankan paket laptop.";
  updateActions();
}
// Local workflow. The portable editor still works without a local worker.
function hasControl(){return ["0.7.4","0.7.4+podcast.1"].includes(health.version);}
const localReady=()=>["0.7.0","0.7.1","0.7.2","0.7.3","0.7.4","0.7.4+podcast.1"].includes(health.version)&&health.mode==="local";
const jobLabels={auto:"Auto clipping",transcribe:"Transkripsi",rank:"Seleksi klip",track:"Framing",render:"Render MP4",batch:"Batch ekspor"};
const jobStatuses={queued:"Antrean",running:"Berjalan",cancelling:"Membatalkan",cancelled:"Dibatalkan",interrupted:"Terhenti",done:"Selesai",error:"Gagal"};
const runningJob=j=>["queued","running","cancelling"].includes(j.status);
const stamp=t=>new Date(t*1000).toLocaleString("id-ID");
const bytes=n=>!Number.isFinite(n)?"—":n>=1073741824?(n/1073741824).toFixed(2)+" GB":n>=1048576?(n/1048576).toFixed(1)+" MB":Math.round(n/1024)+" KB";
function action(label,fn,cls="secondary"){
  const b=el("button","button "+cls+" compact",label);b.type="button";
  b.onclick=async()=>{b.disabled=true;try{await fn();}catch(e){toast(e.message,"error");}finally{b.disabled=false;}};
  return b;
}
function downloadLink(label,url,filename){
  const a=el("a","button secondary compact",label);a.href=url;a.download=filename||"";return a;
}
function openStoredSource(meta,projectData=null,automatic=null){
  if(jobBusy)throw Error("Tunggu proses editor aktif dahulu.");
  close("libraryDialog");close("jobsDialog");close("projectsDialog");
  video.pause();previewPlaying=false;
  if(sourceUrl?.startsWith("blob:"))URL.revokeObjectURL(sourceUrl);
  source={name:meta.name,size:meta.size_bytes};sourceUrl=meta.url;sourceDuration=0;
  mediaId=meta.id;sourceName=meta.name;sourceSize=meta.size_bytes;
  state=fresh();waveform=null;moments=[];selected.clear();activeMoment=null;projectId=null;
  showAutoResult(null);pendingProject=projectData;pendingAuto=automatic;
  $("demoFlag").hidden=true;video.src=sourceUrl;video.load();sync();momentList();
}
async function refreshJobBadge(){
  if(!localReady())return;
  try{const {jobs}=await api("/api/jobs");const n=jobs.filter(runningJob).length;
    $("jobCount").hidden=!n;$("jobCount").textContent=n;
  }catch{}
}
let refreshingJobs=false,lastJobsSignature="";
async function refreshJobs(){
  if(refreshingJobs)return;
  const list=$("jobsList");
  if(!localReady()){list.replaceChildren(el("p","dialog-intro","Antrean persisten memerlukan paket lokal v0.7. Jalankan run-windows.bat atau run.sh."));$("jobsSummary").textContent="Mode browser";return;}
  refreshingJobs=true;
  try{
    const {jobs}=await api("/api/jobs");const active=jobs.filter(runningJob).length;
    $("jobsSummary").textContent=active+" aktif · "+jobs.length+" pekerjaan";
    $("jobCount").hidden=!active;$("jobCount").textContent=active;
    const signature=JSON.stringify(jobs);
    if(signature===lastJobsSignature)return;
    lastJobsSignature=signature;
    list.replaceChildren();
    if(!jobs.length)list.append(el("p","dialog-intro","Belum ada pekerjaan. Mulai Auto clipping dari Studio."));
    for(const j of jobs){
      const row=el("article","workflow-row"),head=el("div","workflow-head"),controls=el("div","workflow-actions");
      head.append(el("h3","",jobLabels[j.kind]||j.kind),el("span","workflow-status "+j.status,jobStatuses[j.status]||j.status));
      row.append(head,el("small","",j.label+" · "+stamp(j.updated_at)+" · percobaan "+j.attempt),el("p","",j.message));
      if(j.status!=="done"){const bar=el("progress");bar.max=100;bar.value=j.progress;row.append(bar);}
      if(runningJob(j)&&j.status!=="cancelling")controls.append(action("Hentikan",async()=>{if(confirm("Hentikan pekerjaan ini? Checkpoint selesai tetap disimpan.")){await api("/api/jobs/"+j.id+"/cancel",{method:"POST"});await refreshJobs();}},"danger"));
      if(["error","interrupted","cancelled"].includes(j.status))controls.append(action(j.status==="error"?"Coba lagi":"Lanjutkan",async()=>{await api("/api/jobs/"+j.id+"/resume",{method:"POST"});await refreshJobs();toast("Pekerjaan masuk antrean.","success");},"primary"));
      if(j.status==="done"){
        if(j.kind==="auto")controls.append(action("Buka rencana",async()=>{
          const full=await api("/api/jobs/"+j.id);const library=await api("/api/library");
          const meta=library.sources.find(m=>m.id===j.media_id);if(!meta)throw Error("Sumber lokal sudah dihapus.");
          openStoredSource(meta,null,{result:full.result,settings:full.request.settings});
        }));
        if(["auto","batch","render"].includes(j.kind)&&!j.output_deleted)controls.append(action("Lihat hasil",async()=>{close("jobsDialog");libraryTab="outputs";dialog("libraryDialog");await refreshLibrary();}));
        if(["transcribe","track","rank"].includes(j.kind))controls.append(action("Unduh JSON",async()=>{
          const full=await api("/api/jobs/"+j.id);downloadText(JSON.stringify(full.result,null,2),"klipin-"+j.kind+"-"+j.id.slice(0,8)+".json","application/json");
        }));
      }
      if(!runningJob(j))controls.append(action("Hapus riwayat",async()=>{
        if(!confirm("Hapus riwayat dan checkpoint pekerjaan ini? Hasil atau salinan eksternal tidak dihapus dari sini."))return;
        await api("/api/jobs/"+j.id+"?confirm=true",{method:"DELETE"});await refreshJobs();
      }));
      row.append(controls);list.append(row);
    }
  }catch(e){lastJobsSignature="";list.replaceChildren(el("p","dialog-intro",e.message));}finally{refreshingJobs=false;}
}
$("navJobs").onclick=()=>{dialog("jobsDialog");refreshJobs();};
$("refreshJobs").onclick=refreshJobs;
setInterval(()=>{if($("jobsDialog").open)refreshJobs();else refreshJobBadge();},2500);

let libraryTab="outputs",libraryData=null;
function renderLibrary(){
  if(!libraryData)return;
  all("[data-library-tab]").forEach(b=>b.classList.toggle("active",b.dataset.libraryTab===libraryTab));
  const list=$("libraryList");list.replaceChildren();
  const records=libraryData[libraryTab]||[];
  if(!records.length)list.append(el("p","dialog-intro",({outputs:"Hasil MP4 atau ZIP muncul setelah proses selesai.",projects:"Simpan proyek dari Studio untuk menyimpan draft lengkap.",sources:"Unggah atau proses video dari Studio untuk menyimpannya secara lokal."})[libraryTab]));
  for(const r of records){
    const row=el("article","workflow-row"),head=el("div","workflow-head"),controls=el("div","workflow-actions");
    if(libraryTab==="outputs"){
      head.append(el("h3","",r.source),el("span","workflow-status done",r.filename.endsWith(".zip")?r.count+" klip · ZIP":"MP4"));
      row.append(head,el("small","",bytes(r.size_bytes)+" · "+stamp(r.created_at)));
      if(r.copy_path)row.append(el("small","","Salinan: "+r.copy_path));
      if(r.copy_warning)row.append(el("p","",r.copy_warning));
      controls.append(downloadLink(r.filename.endsWith(".zip")?"Unduh ZIP":"Unduh MP4",r.url,r.filename));
      controls.append(action("Salin ke folder",async()=>{const res=await api("/api/library/outputs/"+r.id+"/copy",{method:"POST"});toast("Disalin: "+res.copy_path,"success");await refreshLibrary();}));
      controls.append(action("Hapus",async()=>{if(confirm("Hapus hasil internal ini dan checkpoint MP4-nya? Salinan di folder pilihan tidak ikut dihapus.")){await api("/api/library/outputs/"+r.id+"?confirm=true",{method:"DELETE"});await refreshLibrary();}},"danger"));
      row.append(controls);
      if(r.items?.length){const files=el("div","clip-files");for(const item of r.items){const f=el("div","clip-file");f.append(el("span","",String(item.index).padStart(2,"0")+" · "+item.title+" ("+formatTime(item.end-item.start)+")"),downloadLink("MP4",item.url,item.filename));files.append(f);}row.append(files);}
    }else if(libraryTab==="projects"){
      head.append(el("h3","",r.name),el("span","workflow-status","Draft"));
      row.append(head,el("small","",stamp(r.updated_at)));
      controls.append(action("Buka editor",async()=>{const data=await api("/api/library/projects/"+r.id);openStoredSource(data.media,data.project);},"primary"));
      controls.append(action("Hapus draft",async()=>{if(confirm("Hapus draft lokal ini? Video sumber tidak ikut dihapus.")){await api("/api/library/projects/"+r.id+"?confirm=true",{method:"DELETE"});await refreshLibrary();}},"danger"));row.append(controls);
    }else{
      head.append(el("h3","",r.name),el("span","workflow-status",formatTime(r.duration)));row.append(head,el("small","",r.width+"×"+r.height+" · "+bytes(r.size_bytes)));
      controls.append(action("Buka sumber",()=>openStoredSource(r),"primary"));
      controls.append(action("Hapus sumber",async()=>{if(mediaId===r.id)throw Error("Tutup sumber aktif dengan mengimpor video lain sebelum menghapus.");if(confirm("Hapus salinan internal video ini? File asli tidak ikut dihapus.")){await api("/api/library/sources/"+r.id+"?confirm=true",{method:"DELETE"});await refreshLibrary();}},"danger"));row.append(controls);
    }
    list.append(row);
  }
}
async function refreshLibrary(){
  if(!localReady()){$("libraryList").replaceChildren(el("p","dialog-intro","Pustaka disk memerlukan aplikasi lokal v0.7. Draft browser masih tersedia di menu Proyek."));$("saveExportDirectory").disabled=true;return;}
  $("saveExportDirectory").disabled=false;
  try{libraryData=await api("/api/library");
    $("storageUsed").textContent=bytes(libraryData.storage.managed_bytes);$("storageFree").textContent=bytes(libraryData.storage.free_bytes)+" bebas pada disk";
    $("runtimePath").textContent=libraryData.storage.runtime;
    $("exportDirectory").value=libraryData.preferences.export_directory||"";
    renderLibrary();
  }catch(e){$("libraryList").replaceChildren(el("p","dialog-intro",e.message));}
}
$("navLibrary").onclick=()=>{dialog("libraryDialog");refreshLibrary();};
$("refreshLibrary").onclick=refreshLibrary;
all("[data-library-tab]").forEach(b=>b.onclick=()=>{libraryTab=b.dataset.libraryTab;renderLibrary();});
$("saveExportDirectory").onclick=async()=>{try{
  await api("/api/preferences",{...json({export_directory:$("exportDirectory").value.trim()}),method:"PUT"});
  toast("Folder ekspor tersimpan.","success");await refreshLibrary();
}catch(e){toast(e.message,"error");}};
// Server-owned defaults and accounting; no API keys in the browser.
const ctlFields={stt_provider:"ctlStt",ranking_mode:"ctlRanking",render_profile:"ctlProfile",width:"ctlWidth",stt_fallback:"ctlFallback",review_first:"ctlReview",audio_daily_minutes:"ctlAudio",hermes_daily_runs:"ctlRuns",deepgram_usd_hour:"ctlDgRate",elevenlabs_usd_hour:"ctlElRate",go_input_usd_million:"ctlGoIn",go_output_usd_million:"ctlGoOut",vercel_input_usd_million:"ctlVeIn",vercel_output_usd_million:"ctlVeOut"};
const ctlNames={deepgram:"Deepgram",elevenlabs:"ElevenLabs",hermes:"Hermes Director","opencode-go":"OpenCode Go","ai-gateway":"Vercel Token Pass",local:"Whisper lokal"};
const ctlStatus={ok:"Respons diterima",failed:"Gagal",unknown:"Tidak pasti",pending:"Tertunda / belum pasti"};
function applyControlDefaults(settings){
  if(!settings)return;
  controlDefaults=settings;
  sttInitialized=true;
  for(const k of ["ai","auto"]){$(k+"Provider").value=settings.stt_provider;$(k+"ProviderFallback").checked=settings.stt_fallback;}
  $("autoRankMode").value=settings.ranking_mode;
  $("autoRender").checked=!settings.review_first;
  state.renderProfile=settings.render_profile;state.width=settings.width;
  sync();syncSttControls();syncDirectorControls();
}
function controlMetric(label,value,detail){
  const node=el("div","control-metric");node.append(el("span","",label),el("strong","",value),el("small","",detail));return node;
}
async function refreshControl(){
  $("controlMessage").textContent="Memuat AI Control Center…";
  $("controlBody").hidden=true;
  if(!hasControl()){$("controlMessage").textContent="AI Control Center membutuhkan server lokal v0.7.4. Mode browser tetap tersedia.";return;}
  try{
    const d=await api("/api/control"), t=d.today, q=d.quality, settings=d.settings;
    for(const [key,id] of Object.entries(ctlFields)){const field=$(id);if(field.type==="checkbox")field.checked=settings[key];else field.value=settings[key]??"";}
    $("controlMetrics").replaceChildren(
      controlMetric("Audio eksternal", (t.audio_seconds/60).toFixed(1)+" menit", "Batas "+settings.audio_daily_minutes+" menit · termasuk percobaan"),
      controlMetric("Run Hermes", t.hermes_runs+" / "+settings.hermes_daily_runs, t.reported_tokens.toLocaleString("id-ID")+" token dilaporkan · "+t.unknown_token_runs+" run tanpa total"),
      controlMetric("Estimasi parsial",t.estimated_usd==null?"—":"$"+t.estimated_usd.toFixed(4),t.estimate_unknown_count+" percobaan tanpa estimasi · bukan tagihan"),
      controlMetric("Perlu review",q.review_clips+" / "+q.total_clips,"Klip bertanda · "+q.failed_jobs+" job gagal (maks. 100 job terbaru)")
    );
    const configured=d.hermes.configured;
    const rows=[["local",d.providers.local.configured,"Whisper CPU"],["deepgram",d.providers.deepgram.configured,"Nova-3"],["elevenlabs",d.providers.elevenlabs.configured,"Scribe v3"],["hermes",configured,"Dedicated local profile"],["opencode-go",configured,"Rute primary template · DeepSeek V4.1 Flash"],["ai-gateway",configured,"Rute fallback template · tidak memverifikasi token"]];
    $("controlProviders").replaceChildren(...rows.map(([p,ready,model])=>{
      const row=el("div","control-provider"), copy=el("div");copy.append(el("strong","",ctlNames[p]),el("small","",model));const observed=d.observed[p];
      const status=el("div","control-provider-status");status.append(el("span",ready?"director-badge":"",ready?(p==="opencode-go"||p==="ai-gateway"?"Rute profil":"Terkonfigurasi"):"Belum dikonfigurasi"),el("small","",observed?ctlStatus[observed.status]+" · "+stamp(observed.at):"Belum ada observasi"));
      row.append(copy,status);return row;
    }));
    $("controlCheck").disabled=!configured;
    $("controlEvents").replaceChildren(...(d.recent.length?d.recent.map(e=>{
      const row=el("div","control-provider"), copy=el("div");copy.append(el("strong","",ctlNames[e.provider]+(e.route?" → "+ctlNames[e.route]:"")),el("small","",stamp(e.created_at)+" · "+(e.audio_seconds? (e.audio_seconds/60).toFixed(2)+" menit audio":(e.usage.total_tokens??"—")+" token")+" · job "+e.job_id.slice(0,8)));
      row.append(copy,el("span","",ctlStatus[e.status]||e.status));return row;
    }):[el("p","dialog-intro","Belum ada panggilan API tercatat sejak v0.7.4.")]));
    $("controlMessage").textContent="Periode "+d.day+" (UTC). Data persisten pada server; tidak memeriksa saldo provider.";
    $("controlBody").hidden=false;
  }catch(e){$("controlMessage").textContent=e.message;}
}
$("navControl").onclick=()=>{dialog("controlDialog");refreshControl();};
$("controlRefresh").onclick=refreshControl;
$("controlCheck").onclick=async()=>{const b=$("controlCheck");b.disabled=true;try{
  await api("/api/control/hermes-check",json({}));$("controlMessage").textContent="Profil Hermes lokal lolos preflight. Koneksi OpenCode/Vercel dan kuota belum diuji.";
}catch(e){$("controlMessage").textContent=e.message;}finally{b.disabled=false;}};
$("controlSave").onclick=async()=>{
  const payload={};
  for(const [key,id] of Object.entries(ctlFields)){
    const field=$(id);
    if(!field.checkValidity()){field.reportValidity();return;}
    payload[key]=field.type==="checkbox"?field.checked:field.type==="number"||key==="width"?(field.value===""?(key.includes("_usd_")?null:undefined):Number(field.value)):field.value;
    if(payload[key]===undefined){$("controlMessage").textContent="Isi batas penggunaan harian.";return;}
  }
  $("controlSave").disabled=true;
  try{const saved=await api("/api/control/settings",{...json(payload),method:"PUT"});applyControlDefaults(saved);await refreshControl();toast("Default AI dan batas harian tersimpan.","success");}
  catch(e){$("controlMessage").textContent=e.message;}finally{$("controlSave").disabled=false;}
};
countProjects();
sync();
momentList();
checkHealth();
