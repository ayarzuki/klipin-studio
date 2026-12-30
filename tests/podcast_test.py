import unittest

from pydantic import ValidationError

from backend.app import AutoRequest, RenderRequest, build_ass
from backend.podcast import hook_title, podcast_options, opening_duration


def cue(start, end, text):
    return dict(start=start, end=end, text=text)


class PodcastTest(unittest.TestCase):
    def test_clean_defaults_and_override_guard(self):
        settings = AutoRequest(brand="FOO", motionEnabled=True)
        self.assertEqual(settings.podcastPreset, "clean")
        self.assertTrue(settings.openingEnabled)
        self.assertEqual(settings.brand, "")
        self.assertFalse(settings.motionEnabled)
        self.assertFalse(podcast_options(settings, [cue(3, 6, "Naik 50 persen.")], 0, 10))
        with self.assertRaises(ValidationError):
            AutoRequest(podcastPreset="unknown")

    def test_hook_uses_clip_evidence_only(self):
        cues = [cue(0, 3, "Kenapa ini di luar batas?"),
                cue(4, 5, "Coba aja lihat."), cue(6, 9, "Harga sahamnya aja yang jeblok.")]
        self.assertEqual(hook_title(cues, 1, 10), cues[-1]["text"])
        self.assertEqual(hook_title(cues, 1, 3), "")
        self.assertEqual(hook_title([], 0, 30), "")
        cues[0]["words"] = [dict(start=1.5, end=2., word="ini")]
        self.assertEqual(hook_title(cues, 1, 3), "ini")
        self.assertLessEqual(len(hook_title([cue(1, 3, "kata " * 80)],0,4)),56)

    def test_fragment_join_stops_at_speaker_change(self):
        cues = [cue(1, 2, "Bagaimana cara"),cue(2, 4, "memulai usaha?")]
        self.assertEqual(hook_title(cues, 0, 5), "Bagaimana cara memulai usaha?")
        cues[1]["speaker"] = "speaker_2"
        self.assertIn(hook_title(cues, 0, 5), [c["text"] for c in cues])

    def test_hybrid_numeric_only_and_coverage(self):
        settings = AutoRequest(podcastPreset="hybrid")
        self.assertEqual(settings.graphicsMode, "compact")
        cues = [cue(0, 3, "Harga saham."), cue(5, 8, "Penjualan naik 20 persen."),
                cue(10, 13, "Ada tiga langkah."),cue(16, 19, "Pendapatan 100 juta."),
                cue(25, 29, "Dari 100 juta jadi 500 juta.")]
        cards = podcast_options(settings,cues,0,30)
        self.assertEqual(len(cards),2)
        self.assertLessEqual(sum(x["end"]-x["start"] for x in cards),4.5)
        self.assertTrue(all(x["kind"] in ("percentage","comparison","metric") for x in cards))
        self.assertFalse(podcast_options(settings,[cue(0,5,"Tidak mencapai 20 persen.")],0,18))
        self.assertFalse(podcast_options(settings,cues[:1],0,18))

    def test_cinematic_never_covers_intro(self):
        settings = AutoRequest(podcastPreset="cinematic")
        cards = podcast_options(settings,[cue(0,4,"Harga saham.")],0,12)
        self.assertEqual(cards[0]["start"],2)
        self.assertEqual(cards[0]["kind"],"concept")
        settings.openingEnabled=False
        self.assertLess(podcast_options(settings,[cue(0,4,"Harga saham.")],0,12)[0]["start"],2)

    def test_title_window_and_legacy(self):
        self.assertEqual(opening_duration(10,13),1)
        cfg=RenderRequest(start=9,end=25,title="Hook {unsafe}",openingEnabled=True)
        ass=build_ass(cfg,720,1280)
        self.assertIn("0:00:02.00,Title",ass)
        self.assertNotIn("{UNSAFE}",ass)
        cfg.openingEnabled=False
        self.assertIn("0:00:16.00,Title",build_ass(cfg,720,1280))
