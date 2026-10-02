from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    mode: str = "light"
    max_posts: int = 12
    timeout_seconds: float = 15
    request_delay_seconds: float = 1.5
    retries: int = 1
    debug_browser: bool = False
    debug: bool = False


def for_mode(mode: str, max_posts: int | None = None, *, debug_browser: bool = False, debug: bool = False) -> Config:
    if mode != "light":
        raise ValueError("Only Light mode is implemented and verified in this milestone")
    if max_posts is not None and not 1 <= max_posts <= 100:
        raise ValueError("--max-posts must be between 1 and 100")
    return Config(mode=mode, max_posts=max_posts or 12, debug_browser=debug_browser, debug=debug)
