"""Separate weak candidates after tracking, without removing tracker input."""
from collections import deque
from ai_engine.matching.matching import iou


class CandidateReview:
    """One instance per session. Thresholds are preliminary, not probabilities."""

    def __init__(self):
        self.history = deque(maxlen=4)
        self.anchors = deque(maxlen=4)

    def split(self, result, width, height, left=0):
        keep, review, supported = [], [], set()
        anchors = []
        for obj in result["objects"]:
            views = [obj[k] for k in ("original", "enhanced") if obj[k]]
            score = max(v["confidence"] for v in views)
            key = (obj["label"], obj["track_id"])
            tracked = obj["track_id"] is not None
            repeated = tracked and sum(key in ids for ids in self.history) >= 2
            paired = len(views) == 2
            # Preserve a weak observation near a recently strong box, even if
            # the tracker dropped the ID. Weak boxes cannot renew this support.
            family = "vehicle" if obj["label"] in ("car", "truck", "bus") else obj["label"]
            box = views[0]["box"]
            nearby = any(name == family and iou(box, prior) >= .35
                         for frame in self.anchors for name, prior in frame)
            if (score >= .50 and family == "vehicle") or score >= .60 or (paired and tracked):
                anchors.append((family, box))
            reason = None
            if tracked and (paired or score >= .5):
                supported.add(key)
            if obj["status"] == "persistent":
                # Retain the existing uncertainty and pedestrian alert contract.
                pass
            elif obj["label"] == "person":
                if score < .60 and not repeated and not nearby and not (paired and tracked):
                    reason = "weak_person_evidence"
            elif obj["label"] in {"car", "truck", "bus", "motorcycle", "bicycle"}:
                clipped = all(v["box"][0] <= left + width * .04 and
                              v["box"][2] >= left + width * .96 and
                              v["box"][3] >= height * .97 for v in views)
                if clipped and score < .75 and not repeated:
                    reason = "possible_foreground"
                elif not paired and not repeated and not nearby and score < .50:
                    reason = "weak_single_view"
            if reason:
                review.append(dict(obj, review_reason=reason))
            else:
                keep.append(obj)
        self.anchors.append(anchors)
        self.history.append(supported)
        matched = sum(o["status"] == "consistent" for o in keep)
        return dict(objects=keep, review_objects=review,
                    original_objects=sum(o["original"] is not None for o in keep),
                    enhanced_objects=sum(o["enhanced"] is not None for o in keep),
                    consistent_objects=matched, unverified_objects=len(keep) - matched)


class RecallGuard:
    '''Recheck borderline boxes on the common display canvas, per session.'''

    def __init__(self):
        self.recent = deque(maxlen=3)

    def apply(self, result, height):
        small = []
        pending = []
        for obj in result["objects"] + result["review_objects"]:
            view = obj["original"] or obj["enhanced"]
            box = view["box"]
            x, y, right, bottom = box
            h, w = bottom - y, right - x
            reason = obj.get("review_reason")
            # Preserve upright silhouettes when tracking loses a pedestrian.
            upright = h >= .072 * height and h >= 1.65 * w
            restore = reason == "weak_person_evidence" and upright
            if obj["label"] in {"car", "truck", "bus"} and max(h, w) <= .15 * height:
                small.append(box)
                if reason == "weak_single_view":
                    restore = any(iou(box, prior) >= .50
                                  for frame in self.recent for prior in frame)
            if restore:
                kept = dict(obj)
                del kept["review_reason"]
                result["objects"].append(kept)
                for key in ("original", "enhanced"):
                    result[key + "_objects"] += int(obj[key] is not None)
                matched = obj["status"] == "consistent"
                result["consistent_objects" if matched else "unverified_objects"] += 1
            elif reason:
                pending.append(obj)
        self.recent.append(small)
        result["review_objects"] = pending
