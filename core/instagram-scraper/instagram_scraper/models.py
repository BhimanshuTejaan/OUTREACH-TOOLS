from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class ScanError:
    collector: str
    error_type: str
    message: str
    timestamp: str


@dataclass
class Profile:
    username: str
    profile_url: str
    full_name: str | None = None
    instagram_id: str | None = None
    facebook_id: str | None = None
    biography: str | None = None
    external_url: str | None = None
    external_links: list[str] = field(default_factory=list)
    profile_picture_url: str | None = None
    hd_profile_picture_url: str | None = None
    followers_count: int | None = None
    following_count: int | None = None
    posts_count: int | None = None
    video_count: int | None = None
    highlight_count: int | None = None
    highlight_visible_count: int | None = None
    highlight_collection_status: str | None = None
    highlight_list_complete: bool | None = None
    verified: bool | None = None
    private: bool | None = None
    business: bool | None = None
    category: str | None = None
    business_category_name: str | None = None
    country: str | None = None
    joined_at: str | None = None
    recently_joined: bool | None = None
    username_change_count: int | None = None
    verification_date: str | None = None
    related_profiles: list[str] = field(default_factory=list)
    error_state: str | None = None
    error_description: str | None = None
    raw_count_labels: dict[str, str] = field(default_factory=dict)
    source_labels: list[str] = field(default_factory=list)


@dataclass
class MediaChild:
    id: str | None = None
    type: str = "UNKNOWN"
    display_url: str | None = None
    video_url: str | None = None
    width: int | None = None
    height: int | None = None
    original_width: int | None = None
    original_height: int | None = None
    duration_seconds: float | None = None
    tagged_users: list[str] = field(default_factory=list)
    alt_text: str | None = None


@dataclass
class Content:
    id: str | None = None
    shortcode: str | None = None
    url: str | None = None
    owner_id: str | None = None
    owner_username: str | None = None
    owner_full_name: str | None = None
    type: str = "UNKNOWN"
    caption: str | None = None
    hashtags: list[str] = field(default_factory=list)
    mentions: list[str] = field(default_factory=list)
    tagged_users: list[str] = field(default_factory=list)
    collaborators: list[str] = field(default_factory=list)
    first_comment: str | None = None
    alt_text: str | None = None
    location_name: str | None = None
    location_id: str | None = None
    timestamp: int | None = None
    published_at: str | None = None
    likes: int | None = None
    comments: int | None = None
    views: int | None = None
    plays: int | None = None
    shares: int | None = None
    reposts: int | None = None
    saves: int | None = None
    display_url: str | None = None
    image_urls: list[str] = field(default_factory=list)
    video_url: str | None = None
    audio_url: str | None = None
    width: int | None = None
    height: int | None = None
    original_width: int | None = None
    original_height: int | None = None
    duration_seconds: float | None = None
    pinned: bool | None = None
    grid_position: int | None = None
    recency_role: str | None = None
    pin_evidence: str | None = None
    date_precision: str | None = None
    sponsored: bool | None = None
    paid_partnership: bool | None = None
    comments_disabled: bool | None = None
    trial_reel: bool | None = None
    product_type: str | None = None
    audio_id: str | None = None
    song_name: str | None = None
    artist_name: str | None = None
    original_audio: bool | None = None
    audio_muted: bool | None = None
    mute_reason: str | None = None
    carousel: list[MediaChild] = field(default_factory=list)
    comment_sample: list[dict[str, Any]] = field(default_factory=list)
    source_labels: list[str] = field(default_factory=list)
    metric_availability: dict[str, bool] = field(default_factory=dict)


@dataclass
class Highlight:
    id: str | None = None
    title: str | None = None
    cover_url: str | None = None
    item_count: int | None = None
    created_at: str | None = None
    order: int | None = None
    owner_id: str | None = None
    items: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class Scan:
    scan_metadata: dict[str, Any]
    profile: Profile
    posts: list[Content] = field(default_factory=list)
    reels: list[Content] = field(default_factory=list)
    highlights: list[Highlight] = field(default_factory=list)
    stories: list[dict[str, Any]] = field(default_factory=list)
    tagged_posts: list[Content] = field(default_factory=list)
    analytics: dict[str, Any] = field(default_factory=dict)
    errors: list[ScanError] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
