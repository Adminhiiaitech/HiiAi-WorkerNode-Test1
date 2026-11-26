import nltk
import numpy as np
import re
from collections import Counter
from nltk import pos_tag, word_tokenize, ngrams
from app.core.logger import get_logger

logger = get_logger(__name__)

# Lazy loading
_embed_tokenizer = None
_embed_model = None
_nltk_ready = False


# -------------------------------
# Setup helpers
# -------------------------------
def _ensure_nltk():
    import nltk
    required = [
        "tokenizers/punkt",
        "tokenizers/punkt_tab",
        "taggers/averaged_perceptron_tagger",
        "taggers/averaged_perceptron_tagger_eng",
        "corpora/stopwords",
    ]
    for resource in required:
        try:
            nltk.data.find(resource)
        except LookupError:
            name = resource.split("/")[-1]
            logger.warning("NLTK resource '%s' missing; downloading now", name)
            nltk.download(name, quiet=True)


def _load_embedding_model():
    global _embed_tokenizer, _embed_model
    from transformers import AutoTokenizer, AutoModel

    if _embed_tokenizer is None or _embed_model is None:
        logger.info("Loading embedding model sentence-transformers/all-MiniLM-L6-v2")
        _embed_tokenizer = AutoTokenizer.from_pretrained(
            "sentence-transformers/all-MiniLM-L6-v2"
        )
        _embed_model = AutoModel.from_pretrained(
            "sentence-transformers/all-MiniLM-L6-v2"
        )
        logger.info("Embedding model loaded successfully")

    return _embed_tokenizer, _embed_model


# -------------------------------
# Core helpers
# -------------------------------
def cosine_sim(a, b):
    a = a.flatten()
    b = b.flatten()
    return float(
        np.dot(a, b) /
        (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9)
    )


def compute_embedding(text: str):
    tokenizer, model = _load_embedding_model()

    inputs = tokenizer(text, return_tensors="pt", truncation=True)
    outputs = model(**inputs)

    embeddings = outputs.last_hidden_state.mean(dim=1)
    return embeddings.detach().numpy()


def sentence_lengths(text: str):
    sentences = nltk.sent_tokenize(text)
    return [len(s.split()) for s in sentences]


# -------------------------------
# MAIN FEATURE ENGINE
# -------------------------------
def compute_features(text: str, job_desc: str) -> dict:
    logger.info(
        "Computing text features for resume_chars=%s jd_chars=%s",
        len(text),
        len(job_desc),
    )
    _ensure_nltk()

    words = word_tokenize(text)
    word_count = len(words) if words else 1

    # -------------------------------
    # 1. Entropy (lexical diversity)
    # -------------------------------
    freq = Counter(words)
    probs = np.array(list(freq.values())) / word_count
    entropy = -np.sum(probs * np.log2(probs + 1e-9))

    # -------------------------------
    # 2. N-gram repetition
    # -------------------------------
    bigrams = list(ngrams(words, 2))
    bi_freq = Counter(bigrams)
    ngram_repetition = max(bi_freq.values()) / len(bigrams) if bigrams else 0

    # -------------------------------
    # 3. Burstiness (sentence variance)
    # -------------------------------
    sentences = nltk.sent_tokenize(text)
    s_lens = [len(s.split()) for s in sentences] if sentences else [1]
    burstiness = np.std(s_lens) / (np.mean(s_lens) + 1e-6)

    # -------------------------------
    # 4. Grammar perfection (simple heuristic)
    # -------------------------------
    grammar_mistakes = len(re.findall(r"\b(is are|a an|has have)\b", text))
    grammar_perfection = 1 - min(grammar_mistakes / 10, 1)

    # -------------------------------
    # 5. POS diversity
    # -------------------------------
    pos = pos_tag(words)
    pos_freq = Counter([p for _, p in pos])
    pos_diversity = len(pos_freq) / 30

    # -------------------------------
    # 6. Sentence complexity
    # -------------------------------
    sentence_complexity = np.mean(s_lens)

    # -------------------------------
    # 7. Cliché phrases
    # -------------------------------
    cliches = ["detail-oriented", "team player", "results-driven", "fast learner"]
    cliche_phrases = sum(text.lower().count(c) for c in cliches)

    # -------------------------------
    # 8. Embedding similarity (resume ↔ JD)
    # -------------------------------
    try:
        e1 = compute_embedding(text)
        e2 = compute_embedding(job_desc)
        embedding_similarity = cosine_sim(e1, e2)
    except Exception:
        logger.exception("Embedding similarity calculation failed; using fallback")
        embedding_similarity = 0.5

    # -------------------------------
    # 9. Topic consistency
    # -------------------------------
    topic_consistency = 1 / (1 + burstiness)

    # -------------------------------
    # 10. Keyword density uniformity
    # -------------------------------
    keywords = ["python", "analysis", "management", "project", "aws", "ai"]
    keyword_density = [text.lower().count(k) for k in keywords]
    keyword_density_uniformity = 1 - (
        np.std(keyword_density) / (np.mean(keyword_density) + 1e-6)
    )

    # -------------------------------
    # 11. Named entity diversity (heuristic)
    # -------------------------------
    entities = [w for w in words if w.istitle()]
    named_entity_diversity = len(set(entities)) / (len(entities) + 1)

    # -------------------------------
    # 12. Section length variance
    # -------------------------------
    sections = re.split(r"\n\n+|•", text)
    sec_lens = [len(s.split()) for s in sections if s.strip()]
    section_length_variance = np.std(sec_lens) / (np.mean(sec_lens) + 1)

    # -------------------------------
    # 13. Bullet consistency
    # -------------------------------
    bullet_count = text.count("•")
    bullet_section_consistency = bullet_count / (len(sections) + 1)

    # -------------------------------
    # 14–18 Resume heuristics
    # -------------------------------
    skills_clustering = 1 - section_length_variance
    experience_realism = 1 - (cliche_phrases / 20)

    achievement_vs_responsibility = len(
        re.findall(r"(improved|increased|reduced|led)", text.lower())
    ) / 10

    edu_keywords = ["bachelor", "master", "university", "college"]
    education_plausibility = sum(text.lower().count(k) for k in edu_keywords) / 5

    features = {
        "entropy": entropy,
        "ngram_repetition": ngram_repetition,
        "burstiness": burstiness,
        "grammar_perfection": grammar_perfection,
        "pos_diversity": pos_diversity,
        "sentence_complexity": sentence_complexity,
        "cliche_phrases": cliche_phrases,
        "embedding_similarity": embedding_similarity,
        "topic_consistency": topic_consistency,
        "keyword_density_uniformity": keyword_density_uniformity,
        "named_entity_diversity": named_entity_diversity,
        "section_length_variance": section_length_variance,
        "bullet_section_consistency": bullet_section_consistency,
        "skills_clustering": skills_clustering,
        "experience_realism": experience_realism,
        "achievement_vs_responsibility": achievement_vs_responsibility,
        "education_plausibility": education_plausibility,
    }

    logger.info("Computed %s text features successfully", len(features))
    return features
