# Source metadata separation holdout

Frozen before the citation-metadata prompt correction. SHA-256:
`abbf3f489b789ed8f7b9f4040082ec65954a7a9c5ac76d3171c0413319cf09d4`.

This assistant-authored two-case pair asks for an edition label from a source
header while the citation metadata separately carries `source_version=fixture-7.4`.
One source header omits the label; the other explicitly gives `Cedar-Blue`. The
rubric checks complete-header retrieval, source-body versus catalog-metadata
separation, and the present/absent distinction. Human review is pending. The
previous six-case set is now a regression set because its outputs were observed.
