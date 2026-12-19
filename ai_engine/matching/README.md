# AI Engine · matching

`matching.py` sorts same-class candidate pairs by descending IoU and accepts above 0.5 only when both boxes are unused. Ties break by original then enhanced index, so repeated runs agree. Unmatched boxes from either side are kept.

[Member 2 checklist](../README.md)
