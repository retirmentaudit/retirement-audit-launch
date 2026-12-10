"""Launch v1 shows each notary only their own scores.

POOLING_ENABLED stays False until a lawyer reviews combined figures.
engine.score_company and the pooled SQL functions stay in the repo.
private.paidspan_launch.pooling_enabled must match this constant.
Turning pooling on later is a lawyer-reviewed change to both places.
"""

POOLING_ENABLED = False
SCORES_PAGE = "Look up a company" if POOLING_ENABLED else "My company scores"
PERSONAL_SCORE_LABEL = "Based only on your own logged jobs."
