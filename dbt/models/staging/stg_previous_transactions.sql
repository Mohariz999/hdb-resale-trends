-- Staging: the previous snapshot, only used to find revisions.
{{ clean_transactions(source('raw', 'previous_transactions')) }}
