from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, selectinload

from fast_api_blog import models
from fast_api_blog.database import get_db
from fast_api_blog.routers.users import CurrentUser
from fast_api_blog.schemas import PostCreate, PostResponse, PostUpdate

router = APIRouter()


# Get all posts route
# @app.get("/api/posts", response_model=PostResponse)  -- can be done this way too to define the schema
@router.get("")
async def get_posts(db: Annotated[AsyncSession, Depends(get_db)]) -> list[PostResponse]:
    result = await db.execute(
        select(models.Post)
        .options(
            selectinload(models.Post.author)
        )  # selectinload(models.Post.author) : for eager loading relationships
        .order_by(
            models.Post.date_posted.desc()
        )  # order by date_posted in descending order - newest first
    )
    posts = result.scalars().all()

    return posts  # pyright: ignore[reportReturnType]


@router.get("/", include_in_schema=False)
@router.get("/posts", include_in_schema=False)
async def home(db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(
        select(models.Post)
        .options(
            selectinload(models.Post.author)
        )  # selectinload(models.Post.author) : for eager loading relationships
        .order_by(
            models.Post.date_posted.desc()
        )  # order by date_posted in descending order - newest first
    )
    posts = result.scalars().all()

    return posts


# only done a few routes as async (time constraint), but we can convert all routes as async
# Get a single post route
@router.get("/{post_id}", response_model=PostResponse, status_code=status.HTTP_200_OK)
async def get_post(post_id: int, db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(
        select(models.Post)
        .options(
            selectinload(models.Post.author)
        )  # selectinload(models.Post.author) : for eager loading relationships
        .where(models.Post.id == post_id)
    )
    post = result.scalars().first()
    if post:
        return post  # automatically defaults to a 200 OK JSON response
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")


# Create a new post route
@router.post("", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
async def create_post(
    post: PostCreate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    # -------- don't need below steps 1 & 2 anymore, as we are already getting authenticated user from the current_user dependency -----------
    # # Step 1: Check whether the user / author of the posts exists
    # result = db.execute(select(models.User).where(models.User.id == current_user.id))
    # user = result.scalars().first()

    # # Step 2: if not, throw an exceotion and exit
    # if not user:
    #     raise HTTPException(
    #         status_code=status.HTTP_404_NOT_FOUND,
    #         detail="User not found",
    #     )

    # Step 3: if user exists, generate the new post
    new_post = models.Post(
        title=post.title, content=post.content, user_id=current_user.id
    )

    # Step 4: Add to db and refresh for updates
    db.add(new_post)
    await db.commit()
    await db.refresh(
        new_post, attribute_names=["author"]
    )  # attribute_names="author" : for eager loading relationships
    # Populates id, date_posted, AND author
    return new_post


# route to update post - PUT call
@router.put("/{post_id}", response_model=PostResponse)
def update_post_full(
    post_id: int,
    current_user: CurrentUser,
    post_data: PostCreate,  # used 'PostCreate' instead of 'PostUpdate' here, because in put whole object is updated so we need whole post object from the user, whereas in PUT call partial updates are done so we have optional field updates in 'PostUpdate'
    db: Annotated[Session, Depends(get_db)],
):
    result = db.execute(select(models.Post).where(models.Post.id == post_id))
    post = result.scalars().first()
    # post check
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    # -------- don't need below step anymore, as we are already getting authenticated user from the current_user dependency -----------
    # if current_user.id != post.user_id:
    #     result = db.execute(
    #         select(models.User).where(models.User.id == current_user.id),
    #     )
    #     user = result.scalars().first()
    #     if not user:
    #         raise HTTPException(
    #             status_code=status.HTTP_404_NOT_FOUND,
    #             detail="User not found",
    #

    # ownership check - only authorized users can perform this action
    if post.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this post.",
        )

    post.title = post_data.title
    post.content = post_data.content
    # post.user_id = post_data.id # not needed anymore

    db.commit()
    db.refresh(
        post, attribute_names=["author"]
    )  # attribute_names="author" : for eager loading relationships
    return post


# partial post updates - PATCH call
@router.patch("/{post_id}", response_model=PostResponse)
def update_post_partial(
    post_id: int,
    post_data: PostUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    result = db.execute(select(models.Post).where(models.Post.id == post_id))
    post = result.scalars().first()
    # post check
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    # ownership check - only authorized users can perform this action
    if post.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this post.",
        )

    update_data = post_data.model_dump(  # update_data - returns a dict with key:value pair of data that needs to be updated
        exclude_unset=True  #  exclude_unset=True : only set those fields, which are provided by the client and leave rest to their ealier data, if exclude_unset=False and no updated data/field provided, then it would set the field to default value set in the schema i.e 'None' in this case
    )
    for field, value in update_data.items():
        setattr(post, field, value)  # dynamically sets each provided field in the post

    db.commit()
    db.refresh(
        post, attribute_names=["auhor"]
    )  # attribute_names="author" : for eager loading relationships
    return post


# route to delete post
@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(
    post_id: int, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]
):
    result = db.execute(select(models.Post).where(models.Post.id == post_id))
    post = result.scalars().first()
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    # ownership check - only authorized users can perform this action
    if post.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this post.",
        )

    db.delete(post)
    db.commit()
