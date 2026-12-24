"""Analyse avec l'IA les avis déjà en base qui n'ont pas encore de sentiment.

Lancer depuis le dossier backend :
    python -m app.db.analyze_existing_reviews          # seulement les avis pas encore analysés
    python -m app.db.analyze_existing_reviews --all    # tous les avis (après un nouvel entraînement)
"""
import sys
from collections import Counter

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.review import Review
from app.services import review_analysis_service


def main(reanalyze_all: bool = False) -> None:
    db = SessionLocal()
    try:
        query = select(Review)
        if not reanalyze_all:
            query = query.where(Review.sentiment.is_(None))  # seulement les avis vides
        reviews = db.scalars(query).all()

        methods = Counter()
        sentiments = Counter()
        for review in reviews:
            analysis = review_analysis_service.analyze(review.comment, review.rating)
            review.sentiment = analysis["sentiment"]
            review.sentiment_score = analysis["score"]
            review.themes = analysis["themes"]
            review.method = analysis["method"]
            methods[analysis["method"]] += 1
            sentiments[analysis["sentiment"]] += 1

        db.commit()  # tout est enregistré en une fois
        print(f"{len(reviews)} avis analysés")
        print(f"  méthode   : {dict(methods)}")
        print(f"  sentiment : {dict(sentiments)}")
    finally:
        db.close()


if __name__ == "__main__":
    main(reanalyze_all="--all" in sys.argv)