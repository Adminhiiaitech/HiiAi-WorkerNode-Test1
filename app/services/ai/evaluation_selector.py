import os


def get_fitness_evaluation_engine() -> str:
    """Return the active resume-fit evaluation engine."""
    engine = os.getenv("FITNESS_EVALUATION_ENGINE", "jev").strip().lower()
    if engine not in {"llm", "jev"}:
        raise ValueError(
            "FITNESS_EVALUATION_ENGINE must be either 'llm' or 'jev'"
        )
    return engine
