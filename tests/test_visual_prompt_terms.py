"""Offline regression tests for the series' positive and negative visual fields."""
from unittest import TestCase

from truyen_ai.visual_prompts import filter_positive, series_negative


class SeriesTermTests(TestCase):
    def test_no_profile_or_no_match_preserves_original_spacing(self):
        text = "  Mây  bay.\r\n\r\n  Chùa trên núi.  "
        self.assertEqual(text, filter_positive(text, {}))
        self.assertEqual(text, filter_positive(text, {"banned_terms_in_positive": ["ink"]}))
        self.assertEqual("", series_negative({}))

    def test_boundaries_are_unicode_aware_and_terms_are_literal(self):
        language = {"banned_terms_in_positive": ["art", "C++", "a.b", "ao"]}
        text = "ART, artist, earth, art_2, 2art, artế, C++, abc, a.b, ao\u0301, sao."
        self.assertEqual("artist, earth, art_2, 2art, artế, abc, ao\u0301, sao.", filter_positive(text, language))

    def test_longest_phrase_first_across_spaces_but_never_across_lines(self):
        language = {"banned_terms_in_positive": ["3d", "3D render", "oil  painting"]}
        text = "Soft 3D\trender, 3d, oil painting, ink lines.\r\nOil\r\npainting."
        self.assertEqual("Soft, ink lines.\r\nOil\r\npainting.", filter_positive(text, language))

    def test_inline_exclusions_and_attachment_rows_remain_exact(self):
        language = {"banned_terms_in_positive": ["ink", "logo", "watermark", "style"]}
        text = ("Ink, mực tàu. Không thêm LOGO,  watermark.\n"
                "No logo or watermark. Avoid ink.\n"
                "Mẫu 1 · ink-style.png · style · Logo · v1\r\n"
                "Logo, giấy dó.")
        self.assertEqual(text.replace("Ink, ", "").replace("Logo, giấy", "giấy"), filter_positive(text, language))

    def test_monkey_king_and_space_are_not_negations(self):
        language = {"banned_terms_in_positive": ["anime"]}
        self.assertEqual("Ngộ Không mặc áo nâu. Không gian cổ kính.",
                         filter_positive("Ngộ Không mặc áo nâu anime. Không gian anime cổ kính.", language))

    def test_exclusions_end_at_sentence_or_semicolon(self):
        language = {"banned_terms_in_positive": ["ink", "anime"]}
        self.assertEqual("No ink. Wide shot. Tránh anime; góc thấp.",
                         filter_positive("No ink. Anime. Wide shot. Tránh anime; ink, góc thấp.", language))

    def test_all_banned_descriptors_leave_no_punctuation_or_fallback(self):
        language = {"banned_terms_in_positive": ["anime", "ink"]}
        self.assertEqual("", filter_positive("Anime, (ink).", language))
        self.assertEqual("", filter_positive("Anime\nink", language))
        self.assertEqual("anime, ink", series_negative(language))

    def test_negative_preserves_saved_text_and_appends_missing_terms_once(self):
        language = {"canonical_negative_en": "Watermark,  blurry faces\nOil painting",
                    "banned_terms_in_positive": ["  watermark", "Oil  PAINTING", "Ink", "INK", "soft focus"]}
        self.assertEqual("Watermark,  blurry faces\nOil painting\nInk, soft focus", series_negative(language))
        self.assertEqual("  watermark", language["banned_terms_in_positive"][0])
        self.assertEqual("Ink", series_negative({"canonical_negative_en": "Ink"}))
