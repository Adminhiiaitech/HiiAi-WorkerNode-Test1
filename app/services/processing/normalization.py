import math
from app.core.logger import get_logger

logger = get_logger(__name__)


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(x, hi))


def sigmoid_normalize(x: float, midpoint: float = 50, steepness: float = 0.05) -> float:
    return 1 / (1 + math.exp(-steepness * (x - midpoint)))


def normalize_features(stats: dict) -> dict:
    logger.info("Normalizing feature set with %s raw metrics", len(stats))
    raw_perplexity = stats.get("perplexity", 50)
    raw_entropy = stats.get("entropy", 5)
    raw_ngram_rep = stats.get("ngram_repetition", 0)
    raw_burstiness = stats.get("burstiness", 0.5)
    raw_grammar = stats.get("grammar_perfection", 0.5)
    raw_pos_div = stats.get("pos_diversity", 0.5)
    raw_sent_comp = stats.get("sentence_complexity", 15)
    raw_cliche = stats.get("cliche_phrases", 0)
    raw_topic_cons = stats.get("topic_consistency", 0.5)
    raw_keyword_uni = stats.get("keyword_density_uniformity", 0.5)
    raw_named_ent = stats.get("named_entity_diversity", 0.5)
    raw_section_var = stats.get("section_length_variance", 0.5)
    raw_bullet_cons = stats.get("bullet_section_consistency", 0.5)
    raw_skills_clust = stats.get("skills_clustering", 0.5)
    raw_exp_real = stats.get("experience_realism", 0.5)
    raw_achiev = stats.get("achievement_vs_responsibility", 0.5)
    raw_edu_plaus = stats.get("education_plausibility", 0.5)
    raw_embed_sim = stats.get("embedding_similarity", 0.5)

    normalized = {
        "perplexity": clamp(1 - sigmoid_normalize(raw_perplexity, midpoint=30, steepness=0.08)),
        "entropy": clamp(raw_entropy / 12),
        "ngram_repetition": clamp(raw_ngram_rep * 2),
        "burstiness": clamp(raw_burstiness / 2),
        "grammar_perfection": clamp(raw_grammar),
        "pos_diversity": clamp(raw_pos_div),
        "sentence_complexity": clamp(raw_sent_comp / 40),
        "cliche_phrases": clamp(raw_cliche / 20),
        "topic_consistency": clamp(raw_topic_cons),
        "keyword_density_uniformity": clamp((raw_keyword_uni + 1) / 2),
        "named_entity_diversity": clamp(raw_named_ent),
        "section_length_variance": clamp(raw_section_var / 2),
        "bullet_section_consistency": clamp(raw_bullet_cons / 5),
        "skills_clustering": clamp(raw_skills_clust),
        "experience_realism": clamp(raw_exp_real),
        "achievement_vs_responsibility": clamp(raw_achiev / 2),
        "education_plausibility": clamp(raw_edu_plaus / 3),
        "embedding_similarity": clamp((raw_embed_sim + 1) / 2),
    }

    logger.info("Normalized feature set successfully")
    return normalized
