from docsmind.agent.subagents.change_analysis.verify import contains_verbatim, squash


def test_a_quote_without_bullet_glyphs_matches_text_that_has_them():
    page = squash("the entity can choose to either: \n\uf0a7 \nInclude the channel Or \n\u2022 \nSecurely delete the data.")
    assert contains_verbatim("the entity can choose to either: Include the channel Or Securely delete the data.", page)
    assert contains_verbatim("either: \u2022 Include the channel", page)


def test_other_wording_still_does_not_match():
    assert not contains_verbatim("Securely destroy the data", squash("\uf0a7 Securely delete the data"))
