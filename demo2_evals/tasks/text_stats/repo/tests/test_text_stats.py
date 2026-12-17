from text_stats import top_words


def test_basic_counts():
    assert top_words("b a b", 1) == [("b", 2)]


def test_case_insensitive():
    assert top_words("The the THE cat", 1) == [("the", 3)]
