from text_stats import top_words


def test_ties_alphabetical():
    assert top_words("pear apple pear apple fig", 3) == [("apple", 2), ("pear", 2), ("fig", 1)]


def test_apostrophes_and_punctuation():
    assert top_words("Don't stop. don't! 'hello'", 5) == [("don't", 2), ("hello", 1), ("stop", 1)]


def test_n_larger_than_distinct():
    assert top_words("a b", 10) == [("a", 1), ("b", 1)]


def test_n_zero_or_negative():
    assert top_words("a a", 0) == [] and top_words("a a", -1) == []


def test_empty_text():
    assert top_words("", 3) == []
