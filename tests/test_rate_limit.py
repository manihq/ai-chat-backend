from app.rate_limit import LoginRateLimiter


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_blocks_after_the_limit_and_unblocks_when_the_window_passes():
    clock = FakeClock()
    limiter = LoginRateLimiter(max_failures=3, window_seconds=60, clock=clock)

    for _ in range(3):
        assert limiter.retry_after("key") is None
        limiter.record_failure("key")

    assert limiter.retry_after("key") == 60
    clock.now += 45
    assert limiter.retry_after("key") == 15
    clock.now += 15
    assert limiter.retry_after("key") is None


def test_keys_are_counted_separately():
    limiter = LoginRateLimiter(max_failures=1, window_seconds=60, clock=FakeClock())
    limiter.record_failure("a")
    assert limiter.retry_after("a") is not None
    assert limiter.retry_after("b") is None


def test_reset_clears_failures():
    limiter = LoginRateLimiter(max_failures=1, window_seconds=60, clock=FakeClock())
    limiter.record_failure("a")
    limiter.reset("a")
    assert limiter.retry_after("a") is None


def test_old_entries_are_forgotten():
    clock = FakeClock()
    limiter = LoginRateLimiter(max_failures=5, window_seconds=60, clock=clock)
    limiter.record_failure("a")
    clock.now += 61
    limiter.retry_after("a")
    assert limiter._failures == {}
