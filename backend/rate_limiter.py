"""
rate_limiter.py — Free Tier RPM & RPD Scheduler for Google Gemini Models.

Tailored for Google AI Studio Free Tier Quotas:
- 5 RPM (Requests Per Minute) -> 12.0s pacing wait between consecutive calls.
- 250k TPM (Tokens Per Minute) ceiling.
- 20 RPD (Requests Per Day) per model.
- Multi-Model Pool: Automatically cascades to alternate models when a model hits its 20 RPD limit,
  multiplying total daily free capacity to 80-100+ requests per day!
"""

import time
import datetime
import re
import threading
from collections import deque
from typing import Dict, List, Tuple, Optional, Callable, Any


# Exact Free Tier Quotas (Google AI Studio)
FREE_TIER_RPM: Dict[str, int] = {
    "models/gemini-4-helium": 5,         # Gemini 4 fast flagship
    "models/gemini-4-neon": 5,           # Gemini 4 frontier balanced
    "models/gemini-4-carbon": 2,         # Gemini 4 deep reasoning
    "models/gemini-4-hydrogen": 5,       # Gemini 4 everyday baseline
    "models/gemini-helium": 5,           # Latest Gemini Helium alias
    "models/gemini-3.8-flash": 5,        # 5 RPM -> 12.0s pacing wait
    "models/gemini-3.7-flash": 5,        # 5 RPM -> 12.0s pacing wait
    "models/gemini-3.6-flash": 5,        # 5 RPM -> 12.0s pacing wait
    "models/gemini-flash-latest": 5,     # 5 RPM -> 12.0s pacing wait
    "models/gemini-flash-lite-latest": 10,
    "models/gemini-3.1-flash-lite": 10,  # 10 RPM -> 6.0s pacing wait
    "models/gemini-3.5-flash": 5,        # 5 RPM -> 12.0s pacing wait
    "models/gemini-3.5-flash-lite": 10,  # 10 RPM -> 6.0s pacing wait
    "models/gemini-pro-latest": 2,       # 2 RPM -> 30.0s pacing wait
    "models/gemini-3.1-pro-preview": 2,  # 2 RPM -> 30.0s pacing wait
    "models/gemma-4-31b-it": 15,         # 15 RPM
    "models/gemma-4-26b-a4b-it": 15,     # 15 RPM
}

DEFAULT_RPM = 5
DEFAULT_RPD = 20  # 20 requests per day per model on Free Tier
DEFAULT_TPM = 250_000


class ModelScheduler:
    """
    Thread-safe model scheduler and rate limiter for Free Tier.
    Enforces 5 RPM (12s pacing), 60s sliding window, and 20 RPD pool cascading.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._custom_rpm: Dict[str, int] = {}
        self._custom_rpd: Dict[str, int] = {}
        
        # model_id -> deque of timestamps in last 60s (for RPM)
        self._call_history: Dict[str, deque] = {}
        
        # model_id -> timestamp of last executed request
        self._last_call_time: Dict[str, float] = {}
        
        # model_id -> timestamp until which model is in 429 cooldown
        self._cooldown_until: Dict[str, float] = {}
        self._cooldown_reason: Dict[str, str] = {}

        # Daily tracking (resets at midnight UTC)
        self._daily_date: datetime.date = datetime.datetime.now(datetime.timezone.utc).date()
        # Seed known starting counts from user quota dashboard
        self._daily_calls: Dict[str, int] = {
            "models/gemini-3.7-flash": 20,  # 23/20 - daily exhausted
            "models/gemini-3.8-flash": 11,  # 11/20 - 9 remaining
        }

    def _check_and_reset_daily(self) -> None:
        """Reset daily counts if date changed in UTC."""
        current_utc_date = datetime.datetime.now(datetime.timezone.utc).date()
        if current_utc_date != self._daily_date:
            self._daily_date = current_utc_date
            self._daily_calls.clear()

    def get_rpm(self, model: str) -> int:
        """Get the configured RPM for a model (Default: 5 RPM for Free Tier)."""
        with self._lock:
            if model in self._custom_rpm:
                return max(1, self._custom_rpm[model])
            return FREE_TIER_RPM.get(model, DEFAULT_RPM)

    def set_rpm(self, model: str, rpm: int) -> None:
        """Override RPM for a model."""
        with self._lock:
            self._custom_rpm[model] = max(1, rpm)

    def get_rpd_limit(self, model: str) -> int:
        """Get the daily limit (Default: 20 RPD on Free Tier)."""
        with self._lock:
            return self._custom_rpd.get(model, DEFAULT_RPD)

    def set_rpd_limit(self, model: str, rpd: int) -> None:
        with self._lock:
            self._custom_rpd[model] = max(1, rpd)

    def get_daily_calls(self, model: str) -> int:
        """Return total calls made to this model today."""
        with self._lock:
            self._check_and_reset_daily()
            return self._daily_calls.get(model, 0)

    def set_daily_calls(self, model: str, count: int) -> None:
        with self._lock:
            self._daily_calls[model] = max(0, count)

    def is_daily_exhausted(self, model: str) -> bool:
        """Check if model has reached its 20 RPD limit."""
        with self._lock:
            self._check_and_reset_daily()
            limit = self._custom_rpd.get(model, DEFAULT_RPD)
            return self._daily_calls.get(model, 0) >= limit

    def get_min_interval(self, model: str) -> float:
        """
        Minimum seconds between consecutive calls.
        For 5 RPM, this is exactly 60 / 5 = 12.0 seconds.
        """
        rpm = self.get_rpm(model)
        return round(60.0 / rpm, 1)

    def get_calls_in_window(self, model: str) -> int:
        """Return count of requests made in the last 60 seconds."""
        now = time.time()
        with self._lock:
            history = self._call_history.get(model)
            if not history:
                return 0
            while history and (now - history[0] > 60.0):
                history.popleft()
            return len(history)

    def is_in_cooldown(self, model: str) -> Tuple[bool, float, str]:
        """
        Check if model is currently blocked (429 or daily limit reached).
        """
        now = time.time()
        with self._lock:
            self._check_and_reset_daily()
            
            # Check daily quota exhaustion
            limit = self._custom_rpd.get(model, DEFAULT_RPD)
            used = self._daily_calls.get(model, 0)
            if used >= limit:
                return True, 3600.0, f"Daily limit reached ({used}/{limit} RPD)"

            # Check 429 cooldown
            until = self._cooldown_until.get(model, 0.0)
            if until > now:
                remaining = round(until - now, 1)
                reason = self._cooldown_reason.get(model, "429 Rate Limit Cooldown")
                return True, remaining, reason

            return False, 0.0, ""

    def calculate_wait_time(self, model: str) -> Tuple[float, str]:
        """
        Calculate required sleep time before calling this model.
        Returns (wait_seconds, reason_string).
        """
        now = time.time()
        rpm = self.get_rpm(model)
        min_interval = 60.0 / rpm

        with self._lock:
            self._check_and_reset_daily()

            # 1. Check daily limit
            limit = self._custom_rpd.get(model, DEFAULT_RPD)
            if self._daily_calls.get(model, 0) >= limit:
                return 3600.0, f"Daily limit exhausted ({limit}/{limit} RPD)"

            # 2. Check 429 cooldown
            until = self._cooldown_until.get(model, 0.0)
            if until > now:
                rem = until - now
                return rem, f"Quota cooldown (retry in {rem:.1f}s)"

            # 3. Check 60-second sliding window
            history = self._call_history.setdefault(model, deque())
            while history and (now - history[0] > 60.0):
                history.popleft()

            if len(history) >= rpm:
                oldest = history[0]
                window_wait = 60.0 - (now - oldest) + 0.2
                if window_wait > 0:
                    return window_wait, f"Sliding window full ({len(history)}/{rpm} RPM, wait {window_wait:.1f}s)"

            # 4. Check inter-call pacing (12.0s for 5 RPM)
            last_call = self._last_call_time.get(model, 0.0)
            elapsed = now - last_call
            if elapsed < min_interval:
                pace_wait = min_interval - elapsed
                return pace_wait, f"Pacing wait ({pace_wait:.1f}s to maintain {rpm} RPM)"

            return 0.0, "Ready"

    def acquire_slot(
        self,
        model: str,
        on_wait: Optional[Callable[[float, str], None]] = None,
        max_wait: float = 65.0,
    ) -> float:
        """
        Enforce pacing sleep and acquire request slot.
        """
        total_waited = 0.0
        while True:
            wait_time, reason = self.calculate_wait_time(model)
            if wait_time <= 0.05:
                break

            if total_waited + wait_time > max_wait:
                raise TimeoutError(
                    f"Model {model} wait time ({wait_time:.1f}s) exceeds max limit ({max_wait}s). "
                    f"Reason: {reason}"
                )

            if on_wait:
                try:
                    on_wait(wait_time, reason)
                except Exception:
                    pass

            time.sleep(wait_time)
            total_waited += wait_time

        # Record this request
        now = time.time()
        with self._lock:
            self._check_and_reset_daily()
            history = self._call_history.setdefault(model, deque())
            history.append(now)
            self._last_call_time[model] = now
            self._daily_calls[model] = self._daily_calls.get(model, 0) + 1

        return total_waited

    def record_429(self, model: str, error_message: str) -> float:
        """
        Record a 429 error. If error indicates daily quota exhaustion, marks RPD full.
        """
        now = time.time()
        with self._lock:
            # Check if this is a daily quota failure
            if "perday" in error_message.lower() or "per_day" in error_message.lower():
                limit = self._custom_rpd.get(model, DEFAULT_RPD)
                self._daily_calls[model] = limit
                self._cooldown_until[model] = now + 86400.0
                self._cooldown_reason[model] = f"Daily quota limit reached ({limit} RPD)"
                return 86400.0

            # Extract retryDelay if available
            m1 = re.search(r'retry in ([0-9.]+)s', error_message, re.IGNORECASE)
            m2 = re.search(r"['\"]?retryDelay['\"]?:\s*['\"]?([0-9.]+)s?['\"]?", error_message, re.IGNORECASE)

            if m1:
                retry_secs = float(m1.group(1))
            elif m2:
                retry_secs = float(m2.group(1))
            else:
                retry_secs = 25.0

            cooldown = max(5.0, retry_secs + 1.0)
            self._cooldown_until[model] = now + cooldown
            self._cooldown_reason[model] = f"429 Rate limit ({retry_secs:.1f}s retry delay from Google API)"
            return cooldown

    def get_status_summary(self) -> List[Dict[str, Any]]:
        """Return full summary of all models for UI."""
        summary = []
        now = time.time()
        with self._lock:
            self._check_and_reset_daily()
            all_models = list(FREE_TIER_RPM.keys())
            for m in self._custom_rpm:
                if m not in all_models:
                    all_models.append(m)

            for model in all_models:
                rpm = self._custom_rpm.get(model, FREE_TIER_RPM.get(model, DEFAULT_RPM))
                rpd = self._custom_rpd.get(model, DEFAULT_RPD)
                daily_used = self._daily_calls.get(model, 0)
                
                history = self._call_history.get(model, deque())
                active_60s = sum(1 for t in history if now - t <= 60.0)
                
                min_int = round(60.0 / rpm, 1)
                until = self._cooldown_until.get(model, 0.0)
                in_cd = until > now or (daily_used >= rpd)
                
                if daily_used >= rpd:
                    status_text = f"🛑 Daily Quota Full ({daily_used}/{rpd} RPD)"
                    rem_cd = 0.0
                elif until > now:
                    rem_cd = round(until - now, 1)
                    status_text = f"⏳ Cooldown ({rem_cd}s)"
                else:
                    rem_cd = 0.0
                    status_text = "🟢 Ready"

                summary.append({
                    "model": model,
                    "rpm": rpm,
                    "rpd": rpd,
                    "daily_used": daily_used,
                    "min_interval_sec": min_int,
                    "calls_last_60s": active_60s,
                    "in_cooldown": in_cd,
                    "cooldown_remaining_sec": rem_cd,
                    "status_text": status_text,
                })
        return summary


# Global singleton instance
scheduler = ModelScheduler()
