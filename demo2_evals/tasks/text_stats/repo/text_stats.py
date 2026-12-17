"""Small text statistics helpers."""


def top_words(text, n):
    """Return the n most frequent words in `text` as a list of (word, count) tuples.

    Rules:
    - Case-insensitive: "The" and "the" are the same word. Return words lowercased.
    - A word is a run of letters a-z, which may contain apostrophes inside it ("don't").
      Surrounding punctuation and quotes are not part of the word.
    - Sort by count, highest first. Break ties alphabetically.
    - If n is larger than the number of distinct words, return all of them.
    - If n <= 0, return an empty list.
    """
    raise NotImplementedError
