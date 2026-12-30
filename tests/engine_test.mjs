import assert from "node:assert/strict";
import {
  parseSRT,
  toSRT,
  proposeClips,
  buildMotionCards,
  comparisonScale,
  percentageValue,
  cropAt,
  coverCrop,
  formatTime,
  groupCaptionWords,
} from "../dist/engine.js";
const srt =
  "1\n00:00:01,000 --> 00:00:04,000\nKenapa 3 langkah penting?\n\n2\n00:00:04,000 --> 00:00:08,000\nMulai belajar!\n";
const cues = parseSRT(srt);
assert.equal(cues.length, 2);
assert.equal(parseSRT(toSRT(cues, 2, 5))[0].start, 0);
assert.equal(parseSRT(toSRT(cues, 2, 5))[1].end, 3);
assert.throws(() => parseSRT("00:00:09 --> 00:00:01\nSalah"));
assert.ok(proposeClips(cues, 12, 8).length > 0);
assert.equal(proposeClips([], 12).length, 0);
assert.equal(buildMotionCards(cues)[0].value, "3 langkah");
assert.equal(
  cropAt(
    [
      { time: 0, x: 0 },
      { time: 10, x: 1 },
    ],
    5,
  ),
  0.5,
);
assert.equal(formatTime(59.98, true), "01:00.0");
const rich = buildMotionCards([
  { start: 0, end: 4, text: "Dari seratus juta menjadi satu miliar." },
  { start: 5, end: 9, text: "Turun sepuluh persen." },
  { start: 10, end: 14, text: "Harga saham" },
]);
assert.equal(rich[0].kind, "comparison");
assert.equal(rich[0].secondary, "1 miliar");
assert.equal(rich[1].metric, 0.1);
assert.equal(rich[2].motif, "market");
assert.equal(
  cropAt(
    [
      { time: 0, x: 0.5, y: 0 },
      { time: 10, x: 0.5, y: 1 },
    ],
    5,
    0.5,
    "y",
  ),
  0.5,
);
assert.equal(
  buildMotionCards([
    { start: 0, end: 4, text: "Turun dua puluh lima persen." },
  ])[0].metric,
  0.25,
);
assert.equal(
  buildMotionCards([{ start: 0, end: 4, text: "Naik 10.000 persen." }])[0].kind,
  "metric",
);
console.log("15 browser-engine assertions passed");
assert.deepEqual(comparisonScale("100 juta", "1 miliar"), [0.1,1]);
assert.equal(comparisonScale("Rp100 juta", "1 miliar"), null);
assert.equal(comparisonScale("10.000 juta","2 juta"),null);
assert.equal(percentageValue("25,5 persen"),0.255);
assert.equal(percentageValue("150%"),null);
assert.equal(percentageValue("10.000%"),null);
assert.equal(rich[0].layout,"editorial");
console.log("v0.5: 7 tambahan pemeriksaan motion editorial lulus");

const timed=Array.from({length:7},(_,i)=>({start:i*.2,end:i*.2+.18,word:"uji"}));
assert.deepEqual(groupCaptionWords(timed,"punch").map(g=>g.length),[4,3]);
assert.deepEqual(groupCaptionWords(timed,"standard").map(g=>g.length),[6,1]);
assert.equal(groupCaptionWords([{start:0,end:.1,word:"A."},{start:.1,end:.3,word:"B"}],"punch").length,2);
assert.equal(cropAt([],5,.23,"y"),.23);
console.log("v0.6: empat pemeriksaan subtitle & crop lulus");

const baseCrop=coverCrop(1920,1080,9/16,1,.5,.5), zoomed=coverCrop(1920,1080,9/16,1.12,.5,.5);
assert.equal(baseCrop.sh,1080);
assert.ok(zoomed.sw<baseCrop.sw&&zoomed.sh<baseCrop.sh);
assert.equal(zoomed.sx+zoomed.sw/2,960);
assert.equal(zoomed.sy+zoomed.sh/2,540);
console.log("4 smart zoom crop assertions passed");
