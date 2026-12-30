"""Save/load progress manager with safe user directory fallback and unlock logic."""

import json
import os
from typing import Any, Dict, Optional

from game.constants import CONSUL_UNLOCK_TRAVELER_LEVELS
from game.systems.settings import GameSettings
from game.systems.web import IS_WEB, load_save, store_save


class ProgressManager:
    """Manages player progression, stars, best scores, campaign unlock state, and settings IO."""

    def __init__(self, project_root: str, custom_save_path: Optional[str] = None) -> None:
        """Initialize progress manager and load existing progress if available."""
        self.project_root = project_root
        self.save_path = custom_save_path or self._resolve_save_path()
        self.traveler_stars: Dict[int, int] = {}
        self.consul_stars: Dict[int, int] = {}
        self.consul_best_scores: Dict[int, int] = {}
        self.run_best: int = 0
        self.run_count: int = 0
        self.run_level: int = 1  # which case is next: 1 and 2 teach, 3 is the full game
        self.run_wins: int = 0
        self.daily_scores: Dict[str, int] = {}
        self.unlock_all_override: bool = False
        self.settings: GameSettings = GameSettings()
        self.load()

    def _resolve_save_path(self) -> str:
        """Choose a writable user save path via os.path.expanduser with fallback to project root."""
        try:
            home = os.path.expanduser("~")
            if home and home != "~" and os.path.isdir(home):
                save_dir = os.path.join(home, ".border_lines")
                os.makedirs(save_dir, exist_ok=True)
                # v2: real-countries campaign (level ids changed, old saves are not reused)
                return os.path.join(save_dir, "progress_v2.json")
        except OSError:
            pass
        return os.path.join(self.project_root, "progress_v2.json")

    def load(self) -> None:
        """Load progress and settings from JSON, ignoring corrupted files gracefully."""
        try:
            if IS_WEB:
                data = json.loads(load_save() or "{}")
            elif os.path.isfile(self.save_path):
                with open(self.save_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            else:
                return
            if not isinstance(data, dict):
                return
            t_stars = data.get("traveler_stars", {})
            if isinstance(t_stars, dict):
                self.traveler_stars = {int(k): int(v) for k, v in t_stars.items()}
            c_stars = data.get("consul_stars", {})
            if isinstance(c_stars, dict):
                self.consul_stars = {int(k): int(v) for k, v in c_stars.items()}
            c_scores = data.get("consul_best_scores", {})
            if isinstance(c_scores, dict):
                self.consul_best_scores = {int(k): int(v) for k, v in c_scores.items()}
            run = data.get("on_the_run", {})
            if isinstance(run, dict):
                self.run_best = int(run.get("best", 0))
                self.run_count = int(run.get("count", 0))
                self.run_level = max(1, min(3, int(run.get("level", 1))))
                self.run_wins = int(run.get("wins", 0))
                self.daily_scores = {str(k): int(v) for k, v in run.get("daily", {}).items()}
            self.unlock_all_override = bool(data.get("unlock_all_override", False))
            self.settings = GameSettings.from_dict(data.get("settings", {}))
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            # Corrupted file never crashes the game
            self.traveler_stars = {}
            self.consul_stars = {}
            self.consul_best_scores = {}
            self.settings = GameSettings()

    def save(self) -> None:
        """Persist current progress and settings to disk, falling back to project folder on error."""
        payload: Dict[str, Any] = {
            "traveler_stars": {str(k): v for k, v in self.traveler_stars.items()},
            "consul_stars": {str(k): v for k, v in self.consul_stars.items()},
            "consul_best_scores": {str(k): v for k, v in self.consul_best_scores.items()},
            "on_the_run": {
                "best": self.run_best,
                "count": self.run_count,
                "level": self.run_level,
                "wins": self.run_wins,
                "daily": self.daily_scores,
            },
            "unlock_all_override": self.unlock_all_override,
            "settings": self.settings.to_dict(),
        }
        if IS_WEB:
            store_save(json.dumps(payload))
            return
        try:
            with open(self.save_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
        except OSError:
            fallback = os.path.join(self.project_root, "progress.json")
            try:
                with open(fallback, "w", encoding="utf-8") as f:
                    json.dump(payload, f, indent=2)
                self.save_path = fallback
            except OSError:
                pass

    def reset_progress(self) -> None:
        """Clear all completed levels, stars, and overrides, then save."""
        self.traveler_stars.clear()
        self.consul_stars.clear()
        self.consul_best_scores.clear()
        self.run_best = self.run_count = self.run_wins = 0
        self.run_level = 1
        self.daily_scores.clear()
        self.unlock_all_override = False
        self.save()

    def unlock_all(self) -> None:
        """Unlock all Traveler levels and Consul shifts immediately."""
        self.unlock_all_override = True
        self.save()

    def completed_traveler_count(self) -> int:
        """Return how many Traveler levels have been completed with at least 1 star."""
        return sum(1 for stars in self.traveler_stars.values() if stars > 0)

    def is_consul_campaign_unlocked(self) -> bool:
        """Return True if the Consul campaign is unlocked (3+ Traveler levels completed or --unlock-all)."""
        if self.unlock_all_override:
            return True
        completed_first_three = all(self.traveler_stars.get(i, 0) > 0 for i in range(1, CONSUL_UNLOCK_TRAVELER_LEVELS + 1))
        return completed_first_three or self.completed_traveler_count() >= CONSUL_UNLOCK_TRAVELER_LEVELS

    def is_traveler_level_unlocked(self, level_id: int) -> bool:
        """Return True if Traveler level_id is unlocked."""
        if self.unlock_all_override or level_id <= 1:
            return True
        return self.traveler_stars.get(level_id - 1, 0) > 0

    def is_consul_shift_unlocked(self, shift_id: int) -> bool:
        """Return True if Consul shift_id is unlocked."""
        if not self.is_consul_campaign_unlocked():
            return False
        if self.unlock_all_override or shift_id <= 1:
            return True
        return self.consul_stars.get(shift_id - 1, 0) > 0

    def record_traveler_completion(self, level_id: int, stars: int) -> None:
        """Record stars earned on a Traveler level and save progress."""
        prev = self.traveler_stars.get(level_id, 0)
        if stars > prev:
            self.traveler_stars[level_id] = stars
        self.save()

    def skip_lessons(self) -> None:
        """Go straight to the full game."""
        self.run_level = 3
        self.save()

    def record_run(self, score: int, won: bool, daily: str = "", level: int = 3) -> bool:
        """Record a finished On the Run game. Returns True if it is a new best score."""
        if level < 3:  # a lesson: no records, but the next case opens
            self.run_count += 1
            if won:
                self.run_level = max(self.run_level, level + 1)
            self.save()
            return False
        best = self.daily_scores.get(daily, 0) if daily else self.run_best
        self.run_count += 1
        self.run_wins += int(won)
        self.run_best = max(self.run_best, score)
        if daily:
            # Only the last weeks are kept
            self.daily_scores[daily] = max(best, score)
            for old in sorted(self.daily_scores)[:-30]:
                del self.daily_scores[old]
        self.save()
        return score > best

    def record_consul_completion(self, shift_id: int, stars: int, earnings: int) -> None:
        """Record stars and earnings on a Consul shift and save progress."""
        prev_stars = self.consul_stars.get(shift_id, 0)
        if stars > prev_stars:
            self.consul_stars[shift_id] = stars
        prev_score = self.consul_best_scores.get(shift_id, 0)
        if earnings > prev_score:
            self.consul_best_scores[shift_id] = earnings
        self.save()
