import unittest
from CreatorStudioAI.quality_control.qc_engine import parse_audio_detections, parse_video_detections

class QualityControlParserTests(unittest.TestCase):
    def test_black(self):
        parsed = parse_video_detections("[blackdetect] black_start:12.500 black_end:12.792 black_duration:0.292")
        self.assertEqual(parsed["black_intervals"], [{"start":12.5,"end":12.792,"duration":0.292}])
    def test_freeze(self):
        parsed = parse_video_detections("freeze_start:3.000\nfreeze_duration:1.250\nfreeze_end:4.250")
        self.assertEqual(parsed["freeze_intervals"], [{"start":3.0,"end":4.25,"duration":1.25}])
    def test_silence(self):
        self.assertEqual(parse_audio_detections("silence_start:8.000\nsilence_duration:0.750\nsilence_end:8.750"),
                         [{"start":8.0,"end":8.75,"duration":0.75}])
    def test_empty(self):
        self.assertEqual(parse_video_detections(""), {"black_intervals":[],"freeze_intervals":[]})
        self.assertEqual(parse_audio_detections(""), [])

if __name__ == "__main__": unittest.main()
