# Postpone annotation evaluation so User can reference 'Post' before it is defined.
from __future__ import annotations

# UTC and datetime stamp each post with a timezone-aware created time.
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from fast_api_blog.database import Base


class User(Base):
    """Blog account. A user owns many posts."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    # Stored filename only. image_path turns this into a public URL.
    image_file: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
        default=None,
    )

    # Pair with Post.author so both sides of the one-to-many stay in sync.
    posts: Mapped[list[Post]] = relationship(
        back_populates="author",
        cascade="all, delete-orphan",  # cascade="all, delete-orphan" - tells sql that when a user is deleted, then deletes all of it's posts too!!
        # delete-orphan - it also means that if by any chance if a post is removed from the relationship with the user, then it would be deleted too
    )

    @property
    def image_path(self) -> str:
        """Public URL for the profile picture, or the default image."""
        if self.image_file:
            return f"/src/fast_api_blog/media/profile_pics/{self.image_file}"
        return "/src/fast_api_blog/static/profile_pics/default.jpg"


class Post(Base):
    """A blog post written by one user."""

    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # Indexed so listing a user's posts does not scan the whole table.
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    # Lambda runs on each insert. A bare datetime.now(UTC) would freeze at import.
    date_posted: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )

    # Pair with User.posts. (many to one relationship)
    author: Mapped[User] = relationship(back_populates="posts")
