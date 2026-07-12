import sys
import unittest
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from validate_briefing import contains_chinese
from briefing import score_primary_source, score_technical_value, score_noise


class BriefingValidationTests(unittest.TestCase):
    def test_chinese_or_mixed_text_passes(self):
        self.assertTrue(contains_chinese("OpenAI 发布新模型"))

    def test_english_only_text_fails(self):
        self.assertFalse(contains_chinese("OpenAI releases a new model"))

    def test_official_source_scores_above_social_signal(self):
        official = {"source_materials": [{"is_official_source": 1}], "source_names_json": "[]"}
        social = {"source_materials": [], "source_names_json": '["X：个人账号"]'}
        self.assertGreater(score_primary_source(official), score_primary_source(social))

    def test_technical_release_scores_above_celebrity_dispute(self):
        technical = score_technical_value("开源模型权重、LoRA 微调、API 和训练方法", "技术突破")
        dispute = score_technical_value("两位公司创始人在社交平台隔空争论", "行业动态")
        self.assertGreater(technical, dispute)

    def test_speculative_release_and_public_spat_receive_noise_penalty(self):
        penalty = score_noise("", "两位创始人隔空掐架", "某模型可能发布，目前仍是传闻")
        self.assertGreaterEqual(penalty, 0.3)


if __name__ == "__main__":
    unittest.main()
