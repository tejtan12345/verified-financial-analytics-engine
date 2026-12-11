# Reproducibility lock

The holdout manifest selects the lowest 50 SHA-256 ranked IDs among eligible records, independent of gold labels. It excludes the original benchmark documents, the entire previously inspected metrics-generated category, and 3M examples that appeared in the dataset preview. The manifest and frozen source hashes are recorded separately. All predictions are saved before the scoring step reads the gold answers and evidence.

A Windows SQLite connection-close bug was fixed in local tests before the scored run. The initial run was interrupted before predictions were recorded. This is not a holdout-driven rule change.

Model pretraining contamination cannot be ruled out because FinanceBench is public.
