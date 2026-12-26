-- Staging: one clean, typed row per resale transaction in the current snapshot.
{{ clean_transactions(source('raw', 'resale_transactions')) }}
