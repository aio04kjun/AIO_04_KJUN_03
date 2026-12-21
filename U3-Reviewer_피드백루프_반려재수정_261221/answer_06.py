from importlib import import_module

lab = import_module("06_best_score_snapshot")


class LatestOnTie(lab.BestDraftTracker):
    def record(self, attempt, score, draft, note):
        snap = lab.DraftSnapshot(attempt, score, draft, note)
        self.all_versions.append(snap)
        if self.best is None or score >= self.best.score:
            self.best = snap
            return True
        return False


for rule, tracker in [(">", lab.BestDraftTracker()), (">=", LatestOnTie())]:
    selected = []
    for n, score in enumerate([62, 83, 74, 81, 83], 1):
        tracker.record(n, score, f"{n}차 문안", "")
        selected.append(tracker.get_final().attempt)
    best = tracker.get_final()
    print(rule, "선택 차수", selected, "| 최종", best.draft, best.score, "점")
    assert selected[2] == 2 and best.score == 83
    assert best.attempt == (2 if rule == ">" else 5)
