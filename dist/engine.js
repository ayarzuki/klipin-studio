/* Klipin — shared browser editing engine. No uploads, analytics, or paid services. */
const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
const finite = (value, fallback = 0) =>
  Number.isFinite(Number(value)) ? Number(value) : fallback;
const cleanText = (value) =>
  String(value ?? "")
    .replace(/<[^>]*>/g, "")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/\u0000/g, "")
    .trim();

export function formatTime(seconds, precise = false) {
  const n = precise
    ? Math.round(Math.max(0, finite(seconds)) * 10) / 10
    : Math.floor(Math.max(0, finite(seconds)));
  const hours = Math.floor(n / 3600);
  const minutes = Math.floor(n / 60) % 60;
  const secs = precise
    ? (n % 60).toFixed(1).padStart(4, "0")
    : String(Math.floor(n % 60)).padStart(2, "0");
  return `${hours ? `${hours}:` : ""}${String(minutes).padStart(2, "0")}:${secs}`;
}

function parseStamp(value) {
  const parts = value.trim().replace(",", ".").split(":").map(Number);
  if (
    parts.length < 2 ||
    parts.length > 3 ||
    parts.some((n) => !Number.isFinite(n) || n < 0)
  )
    return NaN;
  if (parts.at(-1) >= 60 || (parts.length === 3 && parts[1] >= 60)) return NaN;
  return parts.length === 3
    ? parts[0] * 3600 + parts[1] * 60 + parts[2]
    : parts[0] * 60 + parts[1];
}

export function parseSRT(input) {
  const source = String(input || "")
    .replace(/^\uFEFF/, "")
    .replace(/\r\n?/g, "\n")
    .trim();
  if (!source) return [];
  const lines = source.split("\n");
  const cues = [];
  for (let i = 0; i < lines.length; i++) {
    if (!lines[i].includes("-->")) continue;
    const match = lines[i].match(
      /^\s*([\d:.,]+)\s*-->\s*([\d:.,]+)(?:\s+.*)?$/,
    );
    if (!match)
      throw new Error(`Format waktu subtitle tidak valid pada baris ${i + 1}.`);
    const start = parseStamp(match[1]);
    const end = parseStamp(match[2]);
    if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start)
      throw new Error(
        `Rentang waktu subtitle tidak valid pada baris ${i + 1}.`,
      );
    const body = [];
    while (
      i + 1 < lines.length &&
      lines[i + 1].trim() &&
      !lines[i + 1].includes("-->")
    )
      body.push(lines[++i]);
    const text = cleanText(body.join(" "));
    if (text) cues.push({ start, end, text });
  }
  if (!cues.length)
    throw new Error(
      "Subtitle belum terbaca. Gunakan format SRT atau WebVTT dengan waktu mulai dan selesai.",
    );
  return cues.sort((a, b) => a.start - b.start);
}

function srtStamp(seconds) {
  let n = Math.round(Math.max(0, seconds) * 1000);
  const hours = Math.floor(n / 3600000);
  n %= 3600000;
  const minutes = Math.floor(n / 60000);
  n %= 60000;
  const secs = Math.floor(n / 1000);
  const ms = n % 1000;
  return `${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")},${String(ms).padStart(3, "0")}`;
}

export function toSRT(segments, start = 0, end = Infinity) {
  let count = 0;
  return (segments || [])
    .filter((s) => s.end > start && s.start < end && s.end > s.start)
    .map(
      (s) =>
        `${++count}\n${srtStamp(Math.max(s.start, start) - start)} --> ${srtStamp(Math.min(s.end, end) - start)}\n${cleanText(s.text)}\n`,
    )
    .join("\n");
}

/** Deterministic transcript suggestions, deliberately not a viral/AI score. */
export function proposeClips(
  segments,
  duration,
  targetDuration = 30,
  maxClips = 5,
) {
  const total = finite(duration);
  if (total <= 0 || !segments?.length) return [];
  const target = Math.min(clamp(finite(targetDuration, 30), 5, 180), total);
  const cues = segments
    .filter(
      (s) =>
        s.start >= 0 && s.start < total && s.end > s.start && cleanText(s.text),
    )
    .sort((a, b) => a.start - b.start);
  const candidates = [];
  for (let i = 0; i < cues.length; i++) {
    const first = cues[i];
    const start = Math.max(0, first.start - 0.12);
    const included = [];
    let end = start;
    for (let j = i; j < cues.length; j++) {
      const cue = cues[j];
      if (included.length && cue.start - end > 6) break;
      if (cue.end - start > Math.min(180, target * 1.3) && included.length)
        break;
      included.push(cue);
      end = Math.min(total, start + 180, cue.end + 0.16);
      if (end - start >= target * 0.72 && /[.!?]["”']?$/.test(cue.text.trim()))
        break;
      if (end - start >= target) break;
    }
    if (end - start < Math.min(3, total)) continue;
    const text = included.map((s) => s.text).join(" ");
    const hasQuestion =
      /\?|\b(kenapa|mengapa|bagaimana|pernahkah|what|why|how)\b/i.test(
        first.text,
      );
    const hasNumber = /\d/.test(text);
    const hasLesson =
      /\b(cara|tips|rahasia|kesalahan|penting|pelajaran|hindari|ternyata|belajar|jangan)\b/i.test(
        text,
      );
    const complete = /[.!?]["”']?$/.test(included.at(-1).text.trim());
    const score =
      (hasQuestion ? 3 : 0) +
      (hasNumber ? 2 : 0) +
      (hasLesson ? 2 : 0) +
      (complete ? 1 : 0) -
      Math.abs(end - start - target) / target;
    const reason =
      [
        hasQuestion && "Pembuka berupa pertanyaan",
        hasNumber && "Memuat angka konkret",
        hasLesson && "Memuat poin pembelajaran",
        complete && "Berakhir pada batas kalimat",
      ]
        .filter(Boolean)
        .join(" · ") || "Rentang berdasarkan jeda dan durasi transkrip";
    candidates.push({
      id: `clip-${i}`,
      start: Math.round(start * 100) / 100,
      end: Math.round(end * 100) / 100,
      title:
        first.text.length > 75 ? first.text.slice(0, 72) + "…" : first.text,
      reason,
      method: "transcript",
      _score: score,
    });
  }
  candidates.sort((a, b) => b._score - a._score || a.start - b.start);
  const chosen = [];
  for (const c of candidates) {
    if (
      chosen.some(
        (s) =>
          Math.max(0, Math.min(s.end, c.end) - Math.max(s.start, c.start)) >
          Math.min(s.end - s.start, c.end - c.start) * 0.2,
      )
    )
      continue;
    const { _score, ...item } = c;
    chosen.push(item);
    if (chosen.length >= maxClips) break;
  }
  return chosen;
}

export function buildMotionCards(segments) {
  const cards = [];
  const spoken = {
    nol: 0,
    satu: 1,
    dua: 2,
    tiga: 3,
    empat: 4,
    lima: 5,
    enam: 6,
    tujuh: 7,
    delapan: 8,
    sembilan: 9,
  };
  const words =
    Object.keys(spoken).join("|") +
    "|sepuluh|sebelas|seratus|seribu|ratus|puluh|belas|koma";
  function whole(input) {
    let ts = [...input],
      v = 0;
    if (ts.length === 1 && ts[0] === "seribu") return 1000;
    if (ts[0] === "seratus") {
      v = 100;
      ts = ts.slice(1);
    } else if (ts.length >= 2 && ts[0] in spoken && ts[1] === "ratus") {
      v = 100 * spoken[ts[0]];
      ts = ts.slice(2);
    }
    if (!ts.length) return v;
    if (ts.length === 1) {
      if (ts[0] in spoken) return v + spoken[ts[0]];
      if (ts[0] === "sepuluh" || ts[0] === "sebelas")
        return v + (ts[0] === "sepuluh" ? 10 : 11);
    }
    if (
      ts.length === 2 &&
      ts[0] in spoken &&
      ["puluh", "belas"].includes(ts[1])
    )
      return v + (ts[1] === "puluh" ? 10 * spoken[ts[0]] : 10 + spoken[ts[0]]);
    if (
      ts.length === 3 &&
      ts[0] in spoken &&
      ts[1] === "puluh" &&
      ts[2] in spoken
    )
      return v + 10 * spoken[ts[0]] + spoken[ts[2]];
    return null;
  }
  function normalizePhrase(_, phrase) {
    const ts = phrase.toLowerCase().split(/\s+/),
      i = ts.indexOf("koma");
    if (i >= 0) {
      const n = whole(ts.slice(0, i)),
        x = ts.slice(i + 1);
      if (n !== null && x.length && x.every((t) => t in spoken))
        return n + "," + x.map((t) => spoken[t]).join("") + " ";
      return _;
    }
    const n = whole(ts);
    return n === null ? _ : `${n} `;
  }
  const numberPhrase = new RegExp(
    `\\b((?:${words})(?:\\s+(?:${words}))*)\\s+(?=(?:persen|kali|ribu|juta|miliar|triliun|detik|menit|jam|langkah|tips|ide|klip)\\b)`,
    "gi",
  );
  const concepts = [
    ["market", /\b(?:harga[- ]saham\w*|pasar saham|stock market|saham)\b/i],
    [
      "document",
      /\b(?:laporan(?: keuangan)?|public company|perusahaan publik|pendapatan|laba|report)\b/i,
    ],
    [
      "risk",
      /\b(?:senti(?:men|ment) negatif\w*|risiko|risk|kerugian|rugi|loss)\b/i,
    ],
    ["insight", /\b(?:peluang|opportunity|strategi|strategy|kesimpulan)\b/i],
  ];
  for (const cue of segments || []) {
    if (
      !Number.isFinite(cue.start) ||
      !Number.isFinite(cue.end) ||
      cue.end - cue.start < 0.94
    )
      continue;
    if (cards.length && cue.start < cards.at(-1).end + 0.7) continue;
    const t = String(cue.text).replace(numberPhrase, normalizePhrase);
    const money =
      t.match(
        /(?:Rp\.?\s*\d[\d.,]*(?:\s*(?:ribu|juta|miliar|triliun))?|\d[\d.,]*\s*(?:ribu|juta|miliar|triliun)(?:\s+rupiah)?)/gi,
      ) || [];
    const value = t.match(
      /\d[\d.,]*\s*(?:%|persen|kali|[x×](?!\w)|detik|menit|jam|langkah|tips|ide|klip)/i,
    )?.[0];
    let card = null;
    if (money.length >= 2 && money[0] !== money[1])
      card = {
        kind: "comparison",
        label: "DUA ANGKA DALAM CERITA",
        value: money[0],
        secondary: money[1],
      };
    else if (value) {
      const p = value.match(/(\d+(?:[.,]\d+)?)\s*(?:%|persen)/i),
        n = parseInt(value);
      if (p && !/[.,]\d{3}$/.test(p[1])) {
        const metric = Number(p[1].replace(",", ".")) / 100;
        card = {
          kind: metric <= 1 ? "percentage" : "metric",
          label: "PERSENTASE",
          value,
          metric: clamp(metric, 0, 1),
        };
      } else if (/langkah|tips|ide/i.test(value) && n <= 10)
        card = { kind: "steps", label: "POIN UTAMA", value, metric: n / 10 };
      else card = { kind: "metric", label: "ANGKA DALAM CERITA", value };
    } else if (money.length)
      card = { kind: "metric", label: "ANGKA DALAM CERITA", value: money[0] };
    else
      for (const [motif, regex] of concepts) {
        const m = t.match(regex);
        if (m) {
          card = {
            kind: "concept",
            label: "ILUSTRASI TOPIK",
            value: m[0],
            motif,
          };
          break;
        }
      }
    if (card) {
      cards.push({
        ...card,
        layout: card.kind === "quote" ? "overlay" : "editorial",
        start: cue.start + 0.08,
        end: Math.min(cue.end, cue.start + 3.68),
      });
      if (cards.length >= 100) break;
    }
  }
  return cards;
}

export function downloadBlob(blob, name) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}

const palettes = {
  studio: {
    accent: "#ff9567",
    ink: "#101a2b",
    text: "#ffffff",
    sub: "#b9c7dd",
  },
  bold: { accent: "#d9fa70", ink: "#11140e", text: "#ffffff", sub: "#d4dec0" },
  clean: { accent: "#ff794d", ink: "#faf6ef", text: "#18232e", sub: "#596671" },
};

function rounded(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
  ctx.fill();
}
function linesFor(ctx, text, maxWidth, maxLines = 3) {
  const words = cleanText(text).split(/\s+/);
  const lines = [];
  let line = "";
  for (const word of words) {
    const candidate = line ? line + " " + word : word;
    if (line && ctx.measureText(candidate).width > maxWidth) {
      lines.push(line);
      line = word;
    } else line = candidate;
  }
  if (line) lines.push(line);
  if (lines.length > maxLines) {
    const out = lines.slice(0, maxLines);
    out[maxLines - 1] = out[maxLines - 1].replace(/\s+\S*$/, "") + "…";
    return out;
  }
  return lines;
}

function dimensions(state) {
  const width = clamp(Math.round(finite(state.width, 720)), 240, 1080);
  const long = Math.round((width * 16) / 9 / 2) * 2;
  return state.aspect === "1:1"
    ? { w: width, h: width }
    : state.aspect === "16:9"
      ? { w: long, h: width }
      : { w: width, h: long };
}

const imageCache = new Map();
export function loadBroll(data) {
  if (!imageCache.has(data)) {
    const image = new Image();
    image.src = data;
    imageCache.set(data, image);
  }
  return imageCache.get(data);
}
export function cropAt(points, time, fallback = 0.5, axis = "x") {
  const p = (points || []).slice().sort((a, b) => a.time - b.time);
  const pos = (q) => clamp(finite(q[axis], fallback), 0, 1);
  if (!p.length) return clamp(finite(fallback, 0.5), 0, 1);
  if (time <= p[0].time) return pos(p[0]);
  for (let i = 1; i < p.length; i++)
    if (time <= p[i].time) {
      const a = p[i - 1],
        b = p[i];
      return (
        pos(a) +
        (pos(b) - pos(a)) *
          clamp((time - a.time) / Math.max(0.001, b.time - a.time), 0, 1)
      );
    }
  return pos(p.at(-1));
}
export function comparisonScale(a, b) {
  const parse = (s) => {
    const m = String(s).match(/^\s*(Rp\.?\s*)?(\d+(?:[.,]\d{1,2})?)\s*(ribu|juta|miliar|triliun)?\s*(rupiah)?\s*$/i);
    return m ? [Number(m[2].replace(",", ".")) * ({ribu:1e3,juta:1e6,miliar:1e9,triliun:1e12}[m[3]?.toLowerCase()] || 1), Boolean(m[1] || m[4]), Boolean(m[3])] : null;
  };
  const p = parse(a), q = parse(b);
  if (!p || !q || p[1] !== q[1] || p[2] !== q[2] || !Number.isFinite(p[0]+q[0]) || Math.max(p[0], q[0]) <= 0) return null;
  const max = Math.max(p[0], q[0]);
  return [p[0]/max, q[0]/max];
}
export function percentageValue(value) {
  const m = String(value).match(/^\s*(\d+(?:[.,]\d{1,2})?)\s*(%|persen)\s*$/i);
  const n = m ? Number(m[1].replace(",", "."))/100 : null;
  return n !== null && n >= 0 && n <= 1 ? n : null;
}
function drawEditorialScene(ctx, card, palette, w, h, time) {
  const short = Math.min(w,h), panel = Math.min(w*.83,h*1.38), x=(w-panel)/2;
  const bg="#15202a", grid="#212d38", tile="#253240", track="#485362", soft="#dcd0c8", white="#fff", accent=palette.accent;
  const progress=clamp((time-card.start)/.36,0,1);
  const fade=clamp(Math.min((time-card.start)/.14,(card.end-time)/.14),0,1);
  ctx.save();ctx.globalAlpha=fade;
  const r=(xx,yy,ww,hh,c,animate=false)=>{ctx.fillStyle=c;ctx.fillRect(xx,yy,ww*(animate?progress:1),hh);};
  const t=(s,xx,yy,fs,c=white,maxw=panel*.86)=>{ctx.textAlign="center";ctx.textBaseline="middle";ctx.font=`800 ${Math.max(8,fs)}px system-ui,sans-serif`;ctx.fillStyle=c;ctx.fillText(cleanText(s),xx,yy,maxw);};
  const poly=(points,color)=>{ctx.fillStyle=color;ctx.beginPath();points.forEach(([a,b],i)=>i?ctx.lineTo(a,b):ctx.moveTo(a,b));ctx.closePath();ctx.fill();};
  r(0,0,w,h,bg);
  for(let i=1;i<9;i++)r(w*i/9,0,1,h,grid);
  for(let i=1;i<13;i++)r(0,h*i/13,w,1,grid);
  r(x,h*.215,panel,h*.505,tile);r(x,h*.215,panel,h*.005,accent,true);
  t(card.label.toUpperCase(),w/2,h*.25,short*.034,soft);
  const val=card.value.trim();
  if(card.kind==="comparison" && card.secondary){
    const scale=comparisonScale(val,card.secondary);
    [val,card.secondary].forEach((v,j)=>{
      const yy=h*(.31+j*.19);
      r(x+panel*.065,yy,panel*.87,h*.145,bg);
      t(v,w/2,yy+h*(scale?.058:.072),short*.105,j?accent:white,panel*.79);
      if(scale){const bx=x+panel*.12,bw=panel*.76,by=yy+h*.109;r(bx,by,bw,h*.012,track);r(bx,by,bw*scale[j],h*.012,accent,true);}
    });
    t("VS",w/2,h*.477,short*.041,soft);
    if(scale)t("SKALA RELATIF ANGKA",w/2,h*.675,short*.026,soft);
  } else if(card.kind==="percentage"){
    t(val,w/2,h*.408,short*.20,accent);
    const n=percentageValue(val);
    if(n!==null){const bx=x+panel*.12,bw=panel*.76,by=h*.54;r(bx,by,bw,h*.035,track);r(bx,by,bw*n,h*.035,accent,true);for(let k=0;k<=10;k++)r(bx+bw*k/10,by+h*.045,Math.max(1,short*.002),h*.012,soft);t("0%",bx,h*.625,short*.035,soft);t("100%",bx+bw,h*.625,short*.035,soft);}
    else t("ANGKA DALAM TRANSKRIP",w/2,h*.59,short*.03,soft);
  } else if(card.kind==="steps"){
    t(val,w/2,h*.37,short*.12,accent);
    const n=Number(val.match(/^\s*(\d+)\s*(?:langkah|tips|ide)\s*$/i)?.[1]);
    if(n>=1&&n<=10){const cols=Math.min(5,n), cell=Math.min(panel*.145,h*.095);for(let k=0;k<n;k++){const rr=Math.floor(k/cols),cc=k%cols,total=Math.min(cols,n-rr*cols),xx=(w-total*cell*1.16)/2+cc*cell*1.16,yy=h*.47+rr*cell*1.13;r(xx,yy,cell,cell,bg);r(xx,yy,cell,cell*.07,accent,true);t(String(k+1),xx+cell*.5,yy+cell*.54,Math.min(short*.055,cell*.43),accent);}}
  } else if(card.kind==="concept"){
    const s=Math.min(panel*.42,h*.21), cx=w/2,cy=h*.455;
    r(cx-s*.65,cy-s*.58,s*1.3,s*1.16,bg);
    if(card.motif==="document"){r(cx-s*.30,cy-s*.44,s*.60,s*.86,soft);r(cx-s*.23,cy-s*.31,s*.46,s*.08,accent);for(let k=0;k<3;k++)r(cx-s*.23,cy-s*(.10-k*.16),s*(.37-k*.04),s*.035,tile);poly([[cx+s*.14,cy-s*.44],[cx+s*.30,cy-s*.28],[cx+s*.14,cy-s*.28]],accent);}
    else if(card.motif==="risk"){poly([[cx,cy-s*.45],[cx+s*.46,cy+s*.35],[cx-s*.46,cy+s*.35]],accent);r(cx-s*.035,cy-s*.17,s*.07,s*.30,bg);r(cx-s*.035,cy+s*.18,s*.07,s*.07,bg);}
    else if(card.motif==="market"){r(cx-s*.42,cy+s*.35,s*.84,s*.06,soft);r(cx-s*.42,cy-s*.40,s*.84,s*.06,soft);for(let k=0;k<4;k++)r(cx-s*.36+k*s*.20,cy-s*.29,s*.12,s*.57,k===2?accent:soft);}
    else poly([[cx,cy-s*.48],[cx+s*.10,cy-s*.10],[cx+s*.48,cy],[cx+s*.10,cy+s*.10],[cx,cy+s*.48],[cx-s*.10,cy+s*.10],[cx-s*.48,cy],[cx-s*.10,cy-s*.10]],accent);
    t(val.toUpperCase(),w/2,h*.65,short*.082,white);
  } else if(card.kind==="quote"){
    t("“",w/2,h*.34,short*.15,accent);
    ctx.font=`800 ${short*.054}px system-ui,sans-serif`;linesFor(ctx,val,panel*.85,3).forEach((s,i)=>t(s,w/2,h*.47+i*short*.07,short*.054));
  } else {t(val,w/2,h*.43,short*.155,accent);r(x+panel*.24,h*.57,panel*.52,h*.006,accent,true);t("ANGKA DALAM TRANSKRIP",w/2,h*.625,short*.03,soft);}
  ctx.restore();
}

function drawCinematicScene(ctx,card,palette,w,h,time) {
  const short=Math.min(w,h),panel=Math.min(w*.86,h*1.43),x=(w-panel)/2,wide=w/h>1.2;
  const bg="#121820",tile="#202b35",track="#465261",muted="#a7b7c7",white="#f9f3f3",grid="#1d2630",accent=palette.accent;
  const elapsed=time-card.start,progress=(d=0)=>clamp((elapsed-d)/.23,0,1);
  const opacity=(d=0)=>clamp(Math.min((elapsed-d)/.14,(card.end-time)/.14),0,1);
  const shape=(delay,slide,draw)=>{ctx.save();ctx.globalAlpha=opacity(delay);ctx.translate(slide*(1-progress(delay)),0);draw();ctx.restore();};
  const r=(l,t,ww,hh,c,animate=false,d=0,slide=0)=>shape(d,slide,()=>{ctx.fillStyle=c;ctx.fillRect(l,t,ww*(animate?progress(d):1),hh);});
  const text=(s,l,t,fs,c=white,d=0,slide=0,mw=panel*.86)=>shape(d,slide,()=>{
    ctx.fillStyle=c;ctx.textAlign="center";ctx.textBaseline="middle";ctx.font=`800 ${Math.max(8,fs)}px system-ui,sans-serif`;ctx.fillText(cleanText(s),l,t,mw);
  });
  const poly=(pts,c,d=0)=>shape(d,0,()=>{ctx.fillStyle=c;ctx.beginPath();pts.forEach(([a,b],i)=>i?ctx.lineTo(a,b):ctx.moveTo(a,b));ctx.closePath();ctx.fill();});
  r(0,0,w,h,bg);
  for(let k=-1;k<6;k++){let l=w*k*.27;poly([[l,0],[l+w*.028,0],[l+w*.028+h*.21,h],[l+h*.21,h]],grid);}
  r(x,h*.218,panel,h*.495,tile);r(x,h*.218,panel*.006,h*.495,accent,false,.04);
  r(x+panel*.05,h*.268,panel*.09,h*.004,accent,true,.04);
  text(card.label.toUpperCase(),w/2,h*.255,short*.03,muted,.08,short*.015);
  const val=String(card.value||"").trim(),cx=w/2;
  if(card.kind==="comparison"&&card.secondary){
    const scales=comparisonScale(val,card.secondary);
    [val,card.secondary].forEach((v,j)=>{
      const bw=wide?panel*.425:panel*.88,l=wide?x+panel*(.055+j*.465):x+panel*.06,t=wide?h*.34:h*(.305+j*.181),hh=wide?h*.255:h*.143,d=.10+j*.14;
      r(l,t,bw,hh,bg,false,d,short*.025);text(v,l+bw*.5,t+hh*(scales?.40:.5),short*.103,j?accent:white,d+.05,short*.015,bw*.86);
      if(scales){const bx=l+bw*.09,by=t+hh*.78,bar=bw*.82;r(bx,by,bar,h*.011,track,false,d);r(bx,by,bar*scales[j],h*.011,accent,true,d+.12);}
    });text("VS",cx,h*.465,short*.034,muted,.14);if(scales)text("SKALA RELATIF",cx,h*.673,short*.027,muted,.30);
  }else if(card.kind==="percentage"){
    const n=percentageValue(val),cy=h*.464,outer=Math.min(panel*.24,h*.155),inner=outer*.83;
    function ring(k,f,c,d){shape(d,0,()=>{const a=-Math.PI/2+k*Math.PI*2/36,b=a+Math.max(.002,f*Math.PI*2/36-.023);ctx.fillStyle=c;ctx.beginPath();ctx.arc(cx,cy,outer,a,b);ctx.arc(cx,cy,inner,b,a,true);ctx.closePath();ctx.fill();});}
    if(n!==null){
      for(let k=0;k<36;k++)ring(k,1,track,.04);
      for(let k=0;k<Math.ceil(n*36);k++)ring(k,Math.min(1,n*36-k),accent,.10+.5*k/36);
      text(val.replace(/\s*(persen|%)$/i,"%"),cx,cy,short*.14,white,.13,short*.025,inner*1.7);
      text("0 — 100%",cx,h*.671,short*.029,muted,.25);
    }else{text(val,cx,h*.46,short*.17,accent,.14);text("ANGKA DALAM TRANSKRIP",cx,h*.613,short*.027,muted,.22);}
  }else if(card.kind==="steps"){
    text(val,cx,h*.374,short*.13,white,.10,short*.025);
    const n=Number(val.match(/^\s*(\d+)\s*(langkah|tips|ide)\s*$/i)?.[1]);
    if(n>=1&&n<=10){const cols=Math.min(n,5),cell=Math.min(panel*.145,h*.085),gap=cell*.2;
      for(let k=0;k<n;k++){let row=Math.floor(k/cols),col=k%cols,total=Math.min(cols,n-row*cols),l=(w-total*cell-(total-1)*gap)/2+col*(cell+gap),t=h*.464+row*(cell+gap),d=.14+k*.047;r(l,t,cell,cell,bg,false,d,short*.022);r(l,t,cell,cell*.075,accent,true,d);text(String(k+1),l+cell*.5,t+cell*.54,Math.min(short*.065,cell*.45),accent,d+.05);}}
  }else if(card.kind==="concept"){
    const cy=h*.453,s=Math.min(panel*.37,h*.23);
    poly([[cx,cy-s*.62],[cx+s*.65,cy],[cx,cy+s*.62],[cx-s*.65,cy]],bg,.07);
    if(card.motif==="document"){r(cx-s*.31,cy-s*.43,s*.62,s*.86,muted,false,.12,short*.025);poly([[cx+s*.13,cy-s*.43],[cx+s*.31,cy-s*.25],[cx+s*.13,cy-s*.25]],accent,.21);r(cx-s*.22,cy-s*.27,s*.36,s*.08,accent,true,.18);for(let k=0;k<3;k++)r(cx-s*.22,cy-s*.06+k*s*.17,s*(.42-k*.045),s*.045,tile,true,.24+k*.06);}
    else if(card.motif==="risk"){poly([[cx,cy-s*.49],[cx+s*.47,cy+s*.37],[cx-s*.47,cy+s*.37]],accent,.13);r(cx-s*.035,cy-s*.18,s*.07,s*.30,bg,false,.24);r(cx-s*.035,cy+s*.19,s*.07,s*.07,bg,false,.26);}
    else if(card.motif==="market"){for(let k=0;k<4;k++)r(cx-s*.48+k*s*.25,cy-s*.28,s*.17,s*.57,[1,2].includes(k)?accent:muted,false,.12+k*.055,short*.02);r(cx-s*.5,cy+s*.34,s,s*.055,muted,true,.30);}
    else poly([[cx,cy-s*.48],[cx+s*.10,cy-s*.10],[cx+s*.48,cy],[cx+s*.10,cy+s*.10],[cx,cy+s*.48],[cx-s*.10,cy+s*.10],[cx-s*.48,cy],[cx-s*.10,cy-s*.10]],accent,.14);
    text(val.toUpperCase(),cx,h*.654,short*.078,white,.26,short*.02);
  }else if(card.kind==="quote"){
    text("“",cx,h*.351,short*.18,accent,.06);ctx.font=`800 ${short*.054}px system-ui,sans-serif`;linesFor(ctx,val,panel*.83,3).forEach((v,j)=>text(v,cx,h*.465+j*short*.07,short*.054,white,.15,short*.025));
  }else{text(val,cx,h*.44,short*.18,accent,.14,short*.035);r(x+panel*.23,h*.56,panel*.54,h*.006,accent,true,.23);text("ANGKA DALAM TRANSKRIP",cx,h*.64,short*.028,muted,.30);}
  r(x+panel*.06,h*.7,panel*.88,Math.max(1,h*.002),track,false,.08);
}

export function groupCaptionWords(words,style="standard"){
  const groups=[];let group=[];const limit=style==="punch"?4:6;
  for(const word of words){
    if(group.length&&(group.length>=limit||word.start-group.at(-1).end>.36||group.map(q=>q.word).join(" ").length+word.word.length>36||/[.!?]$/.test(group.at(-1).word.trim()))){groups.push(group);group=[];}
    group.push(word);
  }
  if(group.length)groups.push(group);return groups;
}

export function coverCrop(vw,vh,ratio,zoom=1,x=.5,y=.5){
  const z=clamp(Number(zoom)||1,1,1.25);
  const sw=Math.min(vw,vh*ratio)/z,sh=Math.min(vh,vw/ratio)/z;
  return {sw,sh,sx:(vw-sw)*clamp(x,0,1),sy:(vh-sh)*clamp(y,0,1)};
}
export function openingWindow(state) {
  const duration = state.openingEnabled ? Math.min(2, (state.end - state.start) / 3) : 0;
  return { end: state.start + duration, sample: state.start + Math.min(.45, duration / 2) };
}

// Keep a single decoded frame per player outside JSON drafts. Never seek the audio player.
const posters = new WeakMap();
function posterFor(video, state, signal) {
  const src = video.currentSrc || video.src;
  const {sample} = openingWindow(state);
  const old = posters.get(video);
  if (old && old.src === src && old.sample === sample) return old;
  const item = {src, sample, frame:null};
  posters.set(video,item);
  item.ready = (async () => {
    const decoder = document.createElement("video");
    decoder.muted = true;
    decoder.preload = "auto";
    try {
      decoder.src = src;
      await eventOnce(decoder,"loadedmetadata",20000,signal);
      const seek = eventOnce(decoder,"seeked",20000,signal);
      decoder.currentTime = sample;
      await seek;
      const frame = document.createElement("canvas");
      frame.width = decoder.videoWidth;
      frame.height = decoder.videoHeight;
      frame.getContext("2d").drawImage(decoder,0,0);
      item.frame = frame;
    } finally {
      decoder.removeAttribute("src");
      decoder.load();
    }
  })();
  return item;
}

function drawHook(ctx,title,w,h,margin) {
  const limit = w < h ? 19 : 30;
  const lines = [];
  for (const word of cleanText(title).toUpperCase().split(/\s+/)) {
    if (lines.length && lines.at(-1).length + word.length + 1 <= limit)
      lines[lines.length-1] += " " + word;
    else lines.push(word);
  }
  const fs = Math.min(w*.09,w*1.25/Math.max(1,...lines.map(l=>l.length)),h*.21/(lines.length*1.1));
  ctx.save();
  ctx.textAlign = "left";
  ctx.textBaseline = "top";
  ctx.font = `800 ${fs}px system-ui,sans-serif`;
  ctx.shadowColor = "#08131f";
  ctx.shadowBlur = fs*.13;
  lines.forEach((line,i)=>{
    ctx.fillStyle = i === lines.length-1 ? "#ffd152" : "#fff";
    ctx.fillText(line,margin,h*.60-(lines.length-i)*fs*1.1,w-2*margin);
  });
  ctx.restore();
}

export function drawFrame(ctx, video, state, time = video.currentTime || 0) {
  const { w, h } = dimensions(state);
  const canvas = ctx.canvas;
  if (canvas.width !== w) canvas.width = w;
  if (canvas.height !== h) canvas.height = h;
  const palette = palettes[state.theme] || palettes.studio;
  ctx.save();
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = palette.ink;
  ctx.fillRect(0, 0, w, h);
  const vw = video.videoWidth,
    vh = video.videoHeight;
  const opening = state.openingEnabled && time >= state.start && time < openingWindow(state).end;
  const image = opening ? posters.get(video)?.frame || video : video;
  const cropTime = opening ? openingWindow(state).sample : time;
  const ready = vw && vh && video.readyState >= 2;
  if (ready) {
    if (state.fit === "contain") {
      ctx.fillStyle = "#11151c";
      ctx.fillRect(0, 0, w, h);
      const scale = Math.min(w / vw, h / vh);
      ctx.drawImage(
        image,
        (w - vw * scale) / 2,
        (h - vh * scale) / 2,
        vw * scale,
        vh * scale,
      );
    } else {
      const {sx,sy,sw,sh}=coverCrop(vw,vh,w/h,state.zoom,cropAt(state.cropKeyframes,cropTime,state.cropX),cropAt(state.cropKeyframes,cropTime,state.cropY??.5,"y"));
      ctx.drawImage(image, sx, sy, sw, sh, 0, 0, w, h);
    }
  } else {
    const grad = ctx.createLinearGradient(0, 0, w, h);
    grad.addColorStop(0, "#24384b");
    grad.addColorStop(1, "#111722");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, w, h);
    ctx.fillStyle = "rgba(255,149,103,.16)";
    ctx.beginPath();
    ctx.ellipse(w * 0.8, h * 0.42, w * 0.52, h * 0.3, -0.3, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,.12)";
    ctx.lineWidth = 2;
    for (let i = 0; i < 7; i++) {
      ctx.beginPath();
      ctx.ellipse(
        w * 0.4,
        h * 0.52,
        w * (0.18 + i * 0.07),
        h * (0.1 + i * 0.045),
        -0.35,
        0,
        Math.PI * 2,
      );
      ctx.stroke();
    }
    ctx.textAlign = "center";
    ctx.fillStyle = "#fff";
    ctx.font = `700 ${w * 0.095}px system-ui,sans-serif`;
    ctx.fillText("Cerita kamu,", w / 2, h * 0.43);
    ctx.fillStyle = palette.accent;
    ctx.fillText("versi singkat.", w / 2, h * 0.43 + w * 0.12);
  }
  if (opening) {
    ctx.fillStyle = "rgba(8,19,31,.37)";
    ctx.fillRect(0,0,w,h);
  }
  const broll = !opening && (state.broll || []).find(
    (b) => time >= b.start && time < b.end && b.data,
  );
  if (broll) {
    const img = loadBroll(broll.data);
    if (img.complete && img.naturalWidth) {
      const scale = Math.max(w / img.naturalWidth, h / img.naturalHeight);
      ctx.drawImage(
        img,
        (w - img.naturalWidth * scale) / 2,
        (h - img.naturalHeight * scale) / 2,
        img.naturalWidth * scale,
        img.naturalHeight * scale,
      );
    }
  }
  const card =
    !opening && state.motionEnabled &&
    (state.motionCards || []).find((c) => time >= c.start && time < c.end);
  if (card?.layout === "cinematic") drawCinematicScene(ctx,card,palette,w,h,time);
  else if (card?.layout === "editorial") {
    drawEditorialScene(ctx, card, palette, w, h, time);
  }
  const gradient = ctx.createLinearGradient(0, 0, 0, h);
  gradient.addColorStop(0, "rgba(0,0,0,.48)");
  gradient.addColorStop(0.24, "rgba(0,0,0,0)");
  gradient.addColorStop(0.65, "rgba(0,0,0,0)");
  gradient.addColorStop(1, "rgba(0,0,0,.68)");
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, w, h);
  const margin = w * 0.075;
  if (state.brand) {
    ctx.font = `700 ${w * 0.023}px system-ui,sans-serif`;
    ctx.textAlign = "left";
    const brand = cleanText(state.brand).slice(0, 32).toUpperCase();
    const bw = Math.min(
      w - margin * 2,
      ctx.measureText(brand).width + w * 0.05,
    );
    ctx.fillStyle = "rgba(12,17,24,.58)";
    rounded(ctx, margin, h * 0.055, bw, w * 0.065, w * 0.018);
    ctx.fillStyle = "#fff";
    ctx.fillText(brand, margin + w * 0.025, h * 0.055 + w * 0.044);
  }
  if (opening && state.title) drawHook(ctx,state.title,w,h,margin);
  if (!state.openingEnabled && state.title) {
    ctx.textAlign = "left";
    ctx.font = `800 ${w * 0.062}px system-ui,sans-serif`;
    ctx.fillStyle = "#fff";
    ctx.shadowColor = "rgba(0,0,0,.6)";
    ctx.shadowBlur = w * 0.01;
    linesFor(ctx, state.title, w - margin * 2, 2).forEach((line, i) =>
      ctx.fillText(line, margin, h * 0.18 + i * w * 0.075),
    );
    ctx.shadowBlur = 0;
  }
  if (["cinematic","editorial"].includes(card?.layout)) {
    // Full-frame scene already drawn; preserve brand and captions above it.
  } else if (card?.layout === "compact") {
    const text = card.value + (card.secondary ? "  /  " + card.secondary : "");
    const height = Math.min(w,h)*.115, y=h*(state.brand?.trim() ? .12 : .06);
    ctx.save();
    ctx.globalAlpha = clamp(Math.min(time-card.start, card.end-time)/.14,0,1);
    ctx.fillStyle = "#171c24";
    ctx.fillRect(w*.08,y,w*.84,height);
    ctx.fillStyle = palette.accent;
    ctx.fillRect(w*.08,y,Math.max(3,w*.008),height);
    ctx.fillStyle = "#fff";
    ctx.font = `700 ${height*.5}px system-ui,sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text,w/2,y+height/2,w*.78);
    ctx.restore();
  } else if (card?.kind === "concept") {
    const fade = clamp(
      Math.min((time - card.start) / 0.15, (card.end - time) / 0.15),
      0,
      1,
    );
    const ease = clamp((time - card.start) / 0.36, 0, 1);
    ctx.save();
    ctx.globalAlpha = fade;
    ctx.fillStyle = "#292b32";
    rounded(ctx, w * 0.11, h * 0.3, w * 0.78, h * 0.36, w * 0.035);
    ctx.textAlign = "center";
    ctx.fillStyle = palette.sub;
    ctx.font = `700 ${Math.min(w, h) * 0.028}px system-ui,sans-serif`;
    ctx.fillText(
      cleanText(card.label).toUpperCase(),
      w / 2,
      h * 0.34,
      w * 0.68,
    );
    const symbol =
      { document: "▤", market: "▥", risk: "!", insight: "✦" }[card.motif] ||
      "✦";
    ctx.fillStyle = palette.accent;
    ctx.font = `800 ${Math.min(w, h) * 0.19 * (0.8 + 0.2 * ease)}px system-ui,sans-serif`;
    ctx.textBaseline = "middle";
    ctx.fillText(symbol, w / 2, h * 0.46);
    ctx.textBaseline = "alphabetic";
    ctx.fillStyle = "#fff";
    ctx.font = `800 ${Math.min(w, h) * 0.052}px system-ui,sans-serif`;
    ctx.fillText(cleanText(card.value).toUpperCase(), w / 2, h * 0.6, w * 0.7);
    ctx.fillStyle = palette.accent;
    rounded(
      ctx,
      w * 0.31,
      h * 0.64,
      Math.max(1, w * 0.38 * ease),
      Math.max(2, h * 0.006),
      h * 0.003,
    );
    ctx.restore();
  } else if (card) {
    const ease = clamp((time - card.start) / 0.24, 0, 1);
    const fade = Math.min(1, ease, (card.end - time) / 0.2);
    ctx.save();
    ctx.globalAlpha = clamp(fade, 0, 1);
    const ch = Math.min(h * 0.3, w * 0.42);
    const cy = h * 0.4 + (1 - ease) * w * 0.025;
    ctx.fillStyle = palette.ink;
    rounded(ctx, margin, cy, w - margin * 2, ch, w * 0.035);
    ctx.fillStyle = palette.accent;
    rounded(
      ctx,
      margin + w * 0.05,
      cy + w * 0.05,
      w * 0.08,
      w * 0.008,
      w * 0.004,
    );
    ctx.textAlign = "left";
    ctx.font = `700 ${w * 0.024}px system-ui,sans-serif`;
    ctx.fillStyle = palette.sub;
    ctx.fillText(
      cleanText(card.label).slice(0, 34),
      margin + w * 0.05,
      cy + w * 0.11,
    );
    const value = cleanText(card.value).slice(0, 120);
    function fitText(text, x, y, maxWidth, initial, color, center = false) {
      let fs = initial;
      ctx.font = `800 ${fs}px system-ui,sans-serif`;
      while (ctx.measureText(text).width > maxWidth && fs > w * 0.022) {
        fs -= 1;
        ctx.font = `800 ${fs}px system-ui,sans-serif`;
      }
      ctx.fillStyle = color;
      ctx.textAlign = center ? "center" : "left";
      ctx.fillText(text, x, y, maxWidth);
    }
    const left = margin + w * 0.05,
      inner = w - margin * 2 - w * 0.1;
    if (card.kind === "comparison" && card.secondary) {
      fitText(
        value,
        left + inner * 0.21,
        cy + ch * 0.62,
        inner * 0.41,
        w * 0.063,
        "#fff",
        true,
      );
      fitText(
        "vs",
        left + inner * 0.5,
        cy + ch * 0.62,
        inner * 0.12,
        w * 0.064,
        palette.accent,
        true,
      );
      fitText(
        cleanText(card.secondary),
        left + inner * 0.79,
        cy + ch * 0.62,
        inner * 0.41,
        w * 0.063,
        palette.accent,
        true,
      );
      ctx.fillStyle = palette.sub;
      rounded(
        ctx,
        left,
        cy + ch * 0.84,
        Math.max(1, inner * 0.42 * ease),
        w * 0.012,
        w * 0.006,
      );
      ctx.fillStyle = palette.accent;
      rounded(
        ctx,
        left + inner * 0.58,
        cy + ch * 0.84,
        Math.max(1, inner * 0.42 * ease),
        w * 0.012,
        w * 0.006,
      );
    } else if (card.kind === "quote") {
      ctx.font = `700 ${w * 0.044}px system-ui,sans-serif`;
      ctx.fillStyle = "#fff";
      ctx.textAlign = "center";
      const lines = linesFor(ctx, value, inner, 3);
      lines.forEach((line, i) =>
        ctx.fillText(line, w / 2, cy + ch * 0.47 + i * w * 0.053, inner),
      );
    } else {
      fitText(
        value,
        w / 2,
        cy + ch * 0.64,
        inner,
        w * 0.105,
        palette.accent,
        true,
      );
      const percent = value.match(/(\d+(?:[.,]\d+)?)\s*(?:%|persen)/i);
      if (card.kind === "percentage" || (!card.kind && percent)) {
        const ratio =
          card.kind === "percentage"
            ? card.metric
            : Number(percent[1].replace(",", ".")) / 100;
        ctx.fillStyle = palette.sub;
        ctx.globalAlpha *= 0.3;
        rounded(ctx, left, cy + ch * 0.84, inner, w * 0.018, w * 0.009);
        ctx.globalAlpha = clamp(fade, 0, 1);
        ctx.fillStyle = palette.accent;
        if (ratio > 0)
          rounded(
            ctx,
            left,
            cy + ch * 0.84,
            Math.max(1, inner * clamp(ratio, 0, 1) * ease),
            w * 0.018,
            w * 0.009,
          );
      } else if (card.kind === "steps" || /langkah|tips|ide/i.test(value)) {
        const n = clamp(
          card.kind === "steps"
            ? Math.round(card.metric * 10)
            : parseInt(value) || 1,
          1,
          10,
        );
        for (let i = 0; i < n; i++) {
          ctx.fillStyle = palette.accent;
          rounded(
            ctx,
            w / 2 - (n * w * 0.058) / 2 + i * w * 0.058,
            cy + ch * 0.84,
            Math.max(1, w * 0.042 * ease),
            w * 0.018,
            w * 0.005,
          );
        }
      }
    }
    ctx.restore();
  }
  const cue =
    state.captionsEnabled &&
    (state.captions || []).find((c) => time >= c.start && time < c.end);
  if (cue) {
    const validWords = (cue.words || []).filter(
      (word) => word.word && word.end > word.start,
    );
    const active =
      state.wordHighlight !== false
        ? validWords.findIndex((word) => time >= word.start && time < word.end)
        : -1;
    if(state.wordHighlight!==false && validWords.length && active<0){ctx.restore();return;}
    const group=active>=0?groupCaptionWords(validWords,state.captionGroup).find(g=>g.includes(validWords[active])):null;
    const text = group
      ? group.map((word) => word.word).join(" ")
      : cleanText(cue.text);
    const fs = Math.min(w,h)*.055;
    ctx.font = `750 ${fs}px system-ui,sans-serif`;
    const lines = linesFor(ctx, text, w * 0.8, state.aspect === "16:9" ? 2 : 3);
    const lineHeight = fs * 1.35;
    const boxW = Math.min(
      w * 0.9,
      Math.max(...lines.map((l) => ctx.measureText(l).width)) + w * 0.065,
    );
    const boxH = lines.length * lineHeight + w * 0.04;
    const bottom = state.captionPosition === "safe" && state.aspect === "9:16" ? .78 : .86;
    const boxY = h * bottom - boxH;
    ctx.fillStyle =
      state.theme === "clean" ? "rgba(255,255,255,.95)" : "rgba(8,12,18,.84)";
    rounded(ctx, (w - boxW) / 2, boxY, boxW, boxH, w * 0.018);
    ctx.textAlign = "center";
    ctx.fillStyle = palette.text;
    let wordIndex = 0;
    lines.forEach((line, i) => {
      const y = boxY + w * 0.02 + fs + i * lineHeight;
      if (!group) {
        ctx.fillText(line, w / 2, y);
        return;
      }
      ctx.textAlign = "left";
      let x = (w - ctx.measureText(line).width) / 2;
      for (const word of line.split(/\s+/)) {
        ctx.fillStyle =
          wordIndex === group.indexOf(validWords[active]) ? palette.accent : palette.text;
        ctx.fillText(word, x, y);
        x += ctx.measureText(word + " ").width;
        wordIndex++;
      }
    });
    ctx.fillStyle = palette.accent;
    rounded(
      ctx,
      w / 2 - w * 0.045,
      boxY + boxH + w * 0.016,
      w * 0.09,
      w * 0.006,
      w * 0.003,
    );
  }
  ctx.restore();
}

export function createRenderer(canvas, video, getState) {
  const ctx = canvas.getContext("2d", { alpha: false });
  let running = false,
    frame = 0,
    last = 0;
  let poster = null;
  const render = () => {
    const state = getState();
    if (state.openingEnabled && video.readyState >= 2 && video.currentTime < openingWindow(state).end) {
      const item = posterFor(video, state);
      if (poster !== item) {
        poster = item;
        item.ready.then(() => { if (poster === item) render(); }).catch(() => {});
      }
    }
    drawFrame(ctx, video, state);
  };
  const tick = (now) => {
    if (!running) return;
    if (now - last >= 1000 / 30) {
      render();
      last = now;
    }
    frame = requestAnimationFrame(tick);
  };
  const start = () => {
    if (running) return;
    running = true;
    render();
    frame = requestAnimationFrame(tick);
  };
  const stop = () => {
    running = false;
    cancelAnimationFrame(frame);
  };
  return { render, start, stop, destroy: stop };
}

function eventOnce(target, event, timeout = 20000, signal) {
  return new Promise((resolve, reject) => {
    const cleanup = () => {
      clearTimeout(timer);
      target.removeEventListener(event, ok);
      target.removeEventListener("error", fail);
      signal?.removeEventListener("abort", abort);
    };
    const ok = () => {
      cleanup();
      resolve();
    };
    const fail = () => {
      cleanup();
      reject(
        new Error(
          "Video tidak dapat diputar. Coba video MP4 H.264 atau gunakan engine lokal.",
        ),
      );
    };
    const abort = () => {
      cleanup();
      reject(new DOMException("Ekspor dibatalkan.", "AbortError"));
    };
    const timer = setTimeout(() => {
      cleanup();
      reject(
        new Error(
          "Pemutaran video terlalu lama merespons. Coba rentang lebih pendek.",
        ),
      );
    }, timeout);
    target.addEventListener(event, ok, { once: true });
    target.addEventListener("error", fail, { once: true });
    signal?.addEventListener("abort", abort, { once: true });
    if (signal?.aborted) abort();
  });
}

/** Records the actual rendered canvas plus original audio. Requires foreground playback. */
export async function exportVideo(
  sourceVideo,
  state,
  { onProgress = () => {}, signal } = {},
) {
  if (
    typeof MediaRecorder === "undefined" ||
    !HTMLCanvasElement.prototype.captureStream
  )
    throw new Error(
      "Browser ini belum mendukung ekspor video. Gunakan Chrome desktop atau ekspor MP4 melalui engine lokal.",
    );
  if (document.hidden)
    throw new Error("Buka dan tetap aktif di tab Klipin selama ekspor.");
  const config = JSON.parse(JSON.stringify(state));
  config.start = Math.max(0, finite(config.start));
  config.end = Math.min(
    finite(config.end, sourceVideo.duration),
    sourceVideo.duration,
  );
  if (!Number.isFinite(config.end) || config.end <= config.start)
    throw new Error("Pilih rentang klip yang valid sebelum ekspor.");
  if (config.end - config.start > 180)
    throw new Error(
      "Ekspor browser dibatasi 180 detik per klip. Pilih klip lebih pendek atau gunakan engine lokal.",
    );
  const mime = [
    "video/webm;codecs=vp8,opus",
    "video/webm;codecs=vp9,opus",
    "video/webm",
    "video/mp4",
  ].find((m) => MediaRecorder.isTypeSupported(m));
  if (!mime)
    throw new Error(
      "Format rekaman video tidak tersedia di browser ini. Gunakan engine lokal untuk MP4.",
    );
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx)
    throw new Error(
      "Browser tidak mendukung penyalinan audio. Gunakan engine lokal untuk menjaga suara asli.",
    );
  const context = new AudioCtx();
  const video = document.createElement("video");
  video.playsInline = true;
  video.preload = "auto";
  video.crossOrigin = "anonymous";
  video.style.cssText =
    "position:fixed;bottom:0;left:0;width:1px;height:1px;opacity:0;pointer-events:none";
  video.setAttribute("aria-hidden", "true");
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d", { alpha: false });
  let stream,
    recorder,
    raf,
    monitor,
    visibility,
    abortHandler,
    done = false;
  const chunks = [];
  try {
    await context.resume();
    await Promise.all(
      (config.broll || [])
        .filter((b) => b.data)
        .map(async (b) => {
          const img = loadBroll(b.data);
          if (!img.complete) await img.decode();
        }),
    );
    if (context.state !== "running")
      throw new Error(
        "Audio belum diizinkan browser. Klik ekspor lagi atau gunakan Chrome desktop.",
      );
    video.src = sourceVideo.currentSrc || sourceVideo.src;
    if (!video.src) throw new Error("Pilih video sumber dahulu.");
    document.body.append(video);
    video.load();
    if (video.readyState < 1)
      await eventOnce(video, "loadedmetadata", 20000, signal);
    if (config.start > 0) {
      const seeking = eventOnce(video, "seeked", 20000, signal);
      video.currentTime = config.start;
      await seeking;
    }
    if (video.readyState < 2)
      await eventOnce(video, "loadeddata", 20000, signal);
    if (config.openingEnabled) await posterFor(video,config,signal).ready;
    const audioSource = context.createMediaElementSource(video);
    const destination = context.createMediaStreamDestination();
    audioSource.connect(destination);
    const silent = context.createGain();
    silent.gain.value = 0;
    audioSource.connect(silent);
    silent.connect(context.destination);
    drawFrame(ctx, video, config, config.start);
    stream = canvas.captureStream(30);
    destination.stream.getAudioTracks().forEach((t) => stream.addTrack(t));
    recorder = new MediaRecorder(stream, {
      mimeType: mime,
      videoBitsPerSecond: 5000000,
      audioBitsPerSecond: 128000,
    });
    recorder.addEventListener("dataavailable", (e) => {
      if (e.data.size) chunks.push(e.data);
    });
    const finished = new Promise((resolve, reject) => {
      const complete = () => {
        if (done) return;
        done = true;
        video.pause();
        if (recorder.state !== "inactive") recorder.stop();
      };
      const fail = (error) => {
        if (done) return;
        done = true;
        video.pause();
        if (recorder.state !== "inactive") recorder.stop();
        reject(error);
      };
      recorder.addEventListener("stop", () => resolve(), { once: true });
      recorder.addEventListener(
        "error",
        (e) => fail(e.error || new Error("Ekspor video gagal.")),
        { once: true },
      );
      abortHandler = () =>
        fail(new DOMException("Ekspor dibatalkan.", "AbortError"));
      signal?.addEventListener("abort", abortHandler, { once: true });
      visibility = () => {
        if (document.hidden)
          fail(
            new Error(
              "Ekspor berhenti karena tab tidak aktif. Tetap buka Klipin hingga selesai.",
            ),
          );
      };
      document.addEventListener("visibilitychange", visibility);
      let lastTime = config.start,
        lastAdvance = performance.now();
      monitor = setInterval(() => {
        if (video.currentTime > lastTime + 0.01) {
          lastTime = video.currentTime;
          lastAdvance = performance.now();
        }
        if (video.currentTime >= config.end - 0.02 || video.ended) complete();
        else if (performance.now() - lastAdvance > 15000)
          fail(
            new Error(
              "Video berhenti bergerak saat ekspor. Coba codec lain atau engine lokal.",
            ),
          );
        onProgress(
          clamp(
            (video.currentTime - config.start) / (config.end - config.start),
            0,
            1,
          ),
        );
      }, 50);
      const paint = () => {
        if (done) return;
        drawFrame(ctx, video, config);
        raf = requestAnimationFrame(paint);
      };
      recorder.start(200);
      paint();
      video
        .play()
        .catch(() =>
          fail(
            new Error(
              "Browser menolak pemutaran otomatis. Klik ekspor kembali.",
            ),
          ),
        );
      if (signal?.aborted) abortHandler();
    });
    await finished;
    const actual = recorder.mimeType || mime;
    const blob = new Blob(chunks, { type: actual });
    if (!blob.size)
      throw new Error("Ekspor kosong. Coba lagi dengan klip lebih pendek.");
    onProgress(1);
    return {
      blob,
      extension: actual.includes("mp4") ? "mp4" : "webm",
      mimeType: actual,
    };
  } finally {
    done = true;
    clearInterval(monitor);
    cancelAnimationFrame(raf);
    video.pause();
    if (recorder && recorder.state !== "inactive") recorder.stop();
    stream?.getTracks().forEach((t) => t.stop());
    if (visibility)
      document.removeEventListener("visibilitychange", visibility);
    if (abortHandler) signal?.removeEventListener("abort", abortHandler);
    video.removeAttribute("src");
    video.load();
    video.remove();
    await context.close().catch(() => {});
  }
}
