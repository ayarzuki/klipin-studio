import unittest
from backend.advanced import grounded_cues, motion_options, choose_motion, distinct_candidates, review, safe_zoom
from backend.fusion import SpeakerFusion
from backend.providers.hermes import parse_selection, DirectorError


def cue(a,b,text,speaker=None):
    return dict(start=a,end=b,text=text,speaker=speaker,words=[])


class AdvancedTests(unittest.TestCase):
    def test_no_outside_cue_no_invented_words(self):
        cues=[cue(0,4,"Biaya Rp 900 juta."), cue(4,10,"Ada 20 persen pertumbuhan."), cue(10,16,"Ini informasi yang lain.")]
        self.assertEqual([x["text"] for x in grounded_cues(cues,2,11)],["Ada 20 persen pertumbuhan."])
        cards=motion_options(cues,2,11)
        self.assertTrue(cards)
        self.assertNotIn("900",str(cards))
        self.assertTrue(all(2<=m["start"]<m["end"]<=11 for m in cards))
        self.assertLessEqual(sum(m["end"]-m["start"] for m in cards),9*.36+.001)
        self.assertEqual(choose_motion(cards,[]),[])
        self.assertEqual(len(choose_motion(cards,[cards[0]["id"]])),1)

    def test_negated_percent_is_not_chart(self):
        cards=motion_options([cue(0,5,"Tidak mencapai 90 persen."),cue(5,12,"Ini penjelasan yang lengkap.")],0,12)
        self.assertTrue(cards)
        self.assertNotIn("percentage",[c["kind"] for c in cards])
        self.assertTrue(any(c["kind"]=="quote" for c in cards))

    def test_near_duplicate_and_review(self):
        c=[dict(start=0,end=10,text="Ini contoh kalimat yang lengkap.",title="A"),
           dict(start=20,end=30,text="Ini contoh kalimat yang lengkap.",title="B"),
           dict(start=30,end=40,text="Berbeda sekali tentang tujuan lain.",title="C")]
        self.assertEqual([x["title"] for x in distinct_candidates(c,3)],["A","C"])
        q=review(c[0],[cue(0,2,"Dan ini belum")],{},[])
        self.assertIn("low_caption_coverage",q["flags"])
        self.assertIn("no_face_evidence",q["flags"])
        self.assertEqual(q["description"],"Dan ini belum")

    def test_director_motion_ids_are_canonical(self):
        candidate={"id":"edit-1-1","start":0,"end":10,"title":"Asli","text":"Teks","motion_options":[{"id":"motion-1","kind":"quote"}]}
        result=parse_selection('{"selections":[{"id":"edit-1-1","score":80,"reason":"context","motion_ids":["motion-1"]}]}',[candidate],1)
        self.assertEqual(result[0]["motion_ids"],["motion-1"])
        with self.assertRaises(DirectorError):
            parse_selection('{"selections":[{"id":"edit-1-1","score":80,"reason":"context","motion_ids":["motion-2"]}]}',[candidate],1)

    def test_fusion_requires_independent_evidence_silence_and_cut(self):
        f=SpeakerFusion([cue(0,9,"ucapan","speaker_0")],0,9,1.)
        self.assertFalse(f.step(.1,{1:.7,2:.2},{1,2},2,False,True)[-1])
        for t in (1,2,3):
            self.assertTrue(f.step(t,{1:1.3,2:.1},{1,2},1,True,True)[-2])
        self.assertFalse(f.step(4,{1:.7,2:.2},{1,2},2,False,True)[-1])
        self.assertEqual(f.step(4.2,{1:.7,2:.2},{1,2},2,False,True)[0],1)
        self.assertEqual(f.summary()["fusion_samples"],1)
        self.assertFalse(f.step(4.3,{1:.7,2:.2},{1,2},2,False,False)[-1])
        self.assertFalse(f.step(4.4,{1:.7,2:1.5},{1,2},2,False,True)[-1])
        f.reset()
        self.assertFalse(f.step(5,{1:.7,2:.2},{1,2},2,False,True)[-1])
        overlap=SpeakerFusion([cue(0,10,"a","speaker_0"),cue(2,4,"b","speaker_1")],0,10,1.)
        self.assertIsNone(overlap.label_at(3))

    def test_zoom_small_stable_faces_only(self):
        track=dict(samples=15,detections=15,active_speaker_samples=12,median_face_height=.18)
        self.assertEqual(safe_zoom(track),1.12)
        self.assertEqual(safe_zoom(dict(track,shot_changes=1)),1.)
        self.assertEqual(safe_zoom(dict(track,multi_face_samples=1)),1.)
