# import math
# import torch
# import random
# from typing import Dict
# import asyncio
# from transformers import AutoTokenizer, AutoModelForCausalLM

# from app.services.processing.features_service import compute_features
# from app.services.processing.normalization import normalize_features
# from app.core.logger import get_logger

# logger = get_logger(__name__)

# # -------------------------------
# # Model loading (lazy)
# # -------------------------------
# MODEL_NAME = "gpt2"

# _tokenizer = None
# _model = None


# def _load_model():
#     global _tokenizer, _model

#     if _tokenizer is None or _model is None:
#         logger.info("Loading stats model %s", MODEL_NAME)
#         _tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
#         _model = AutoModelForCausalLM.from_pretrained(MODEL_NAME)
#         _model.eval()
#         logger.info("Stats model %s loaded successfully", MODEL_NAME)

#     return _tokenizer, _model


# # -------------------------------
# # Perplexity / likelihood
# # -------------------------------
# def get_log_likelihood(text: str) -> float:
#     logger.info("Calculating log likelihood for text_chars=%s", len(text))
#     tokenizer, model = _load_model()

#     encodings = tokenizer(
#         text,
#         return_tensors="pt",
#         truncation=True,
#         max_length=512
#     )

#     with torch.no_grad():
#         outputs = model(**encodings, labels=encodings["input_ids"])

#     loss = outputs.loss.item()
#     logger.info("Calculated log likelihood successfully")
#     return loss


# # -------------------------------
# # DetectGPT-style scoring
# # -------------------------------
# def perturb_text(text: str, num_samples: int = 10):
#     words = text.split()
#     variations = []

#     for _ in range(num_samples):
#         w = words[:]

#         if len(w) > 5:
#             # drop word
#             w.pop(random.randint(0, len(w) - 1))

#         if len(w) > 5:
#             # swap
#             i, j = random.sample(range(len(w)), 2)
#             w[i], w[j] = w[j], w[i]

#         variations.append(" ".join(w))

#     return variations


# def detectgpt_score(text: str) -> float:
#     if not text.strip():
#         logger.warning("DetectGPT score requested for empty text")
#         return 0.0

#     orig = get_log_likelihood(text)

#     perturbed = [
#         get_log_likelihood(p)
#         for p in perturb_text(text, 5)
#     ]

#     avg = sum(perturbed) / len(perturbed)

#     score = avg - orig
#     logger.info("Calculated DetectGPT score=%s", score)
#     return score


# # -------------------------------
# # Final scoring
# # -------------------------------
# def calculate_final_ai_score(stats: Dict) -> float:
#     weights = {
#         "perplexity": 0.18,
#         "entropy": 0.08,
#         "ngram_repetition": 0.07,
#         "burstiness": 0.06,
#         "grammar_perfection": 0.12,
#         "pos_diversity": 0.06,
#         "sentence_complexity": 0.05,
#         "cliche_phrases": 0.04,
#         "topic_consistency": 0.06,
#         "keyword_density_uniformity": 0.04,
#         "named_entity_diversity": 0.03,
#         "section_length_variance": 0.06,
#         "bullet_section_consistency": 0.03,
#         "skills_clustering": 0.07,
#         "experience_realism": 0.07,
#         "achievement_vs_responsibility": 0.04,
#         "education_plausibility": 0.04,
#         "embedding_similarity": 0.15,
#     }

#     return sum(stats[k] * weights[k] for k in weights if k in stats) * 10


# # -------------------------------
# # MAIN ENTRY
# # -------------------------------
# async def analyze_text(text: str, job_desc: str = "") -> dict:
#     logger.info(
#         "Analyzing text for AI indicators resume_chars=%s jd_chars=%s",
#         len(text or ""),
#         len(job_desc or ""),
#     )
#     if not text or len(text.strip()) < 50:
#         logger.warning("Insufficient extracted text for authenticity analysis")
#         raise ValueError("Insufficient readable text for authenticity analysis")

#     # Step 1: perplexity
#     # perplexity = math.exp(get_log_likelihood(text))
#     loss = await asyncio.to_thread(get_log_likelihood, text)
#     perplexity = math.exp(loss)

#     # Step 2: NLP features
#     extra_features = await asyncio.to_thread(compute_features, text, job_desc)

#     raw_stats = {
#         "perplexity": perplexity,
#         **extra_features
#     }

#     # Step 3: normalization
#     normalized_stats = normalize_features(raw_stats)

#     # Step 4: final score
#     final_ai_score = calculate_final_ai_score(normalized_stats)

#     # small penalty
#     if normalized_stats.get("embedding_similarity", 1) < 0.4:
#         final_ai_score += 1.5

#     final_ai_score = min(max(final_ai_score, 0), 10)

#     # Step 5: convert
#     fake_prob = min(max(final_ai_score * 10, 0), 100)
#     authenticity = round(100 - fake_prob, 2)

#     result = {
#         "perplexity": perplexity,
#         "authenticity_quotient": authenticity,
#         **extra_features,
#         "final_ai_score": final_ai_score,
#         "normalized_stats": normalized_stats
#     }

#     logger.info(
#         "Completed AI analysis authenticity=%s final_ai_score=%s",
#         authenticity,
#         final_ai_score,
#     )
#     return result
