"""Static editorial and conversion-path acceptance."""
from app.editorial_library import ARTICLES,BY_SLUG

def test_editorial_launch_content():
    assert len(ARTICLES)==len(BY_SLUG)
    for slug in ("first-30-days-with-ai-business-growth","is-300-dollar-ai-growth-subscription-worth-it"):
        article=BY_SLUG[slug]
        assert len(article["sections"])>=6
        assert "/assessment" in article["links"]
        assert "$300" in str(article) or "USD 300" in str(article)
    assert "illustrative figures" in str(BY_SLUG["is-300-dollar-ai-growth-subscription-worth-it"])
