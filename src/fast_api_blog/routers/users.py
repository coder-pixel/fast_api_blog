from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from fast_api_blog import models
from fast_api_blog.database import get_db
from fast_api_blog.schemas import PostResponse, UserCreate, UserResponse, UserUpdate

router = APIRouter()

# @router.get("/")
# def home():
#     return {"message": "hello world"}


@router.post("", response_model=UserResponse, status_code=status.HTTP_200_OK)
async def create_user(
    user: UserCreate, db: Annotated[AsyncSession, Depends(get_db)]
):  # Depends() : dependency injection -> fast api automatically handles the db connection before this fn call on this endpoint
    result = await db.execute(
        select(models.User).where(models.User.username == user.username)
    )

    existing_user = result.scalars().first()  # get the first result / user object from the databse if there's a match otherwise would return 'None'
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already exists",
        )
    result = await db.execute(
        select(models.User).where(models.User.email == user.email),
    )
    existing_email = result.scalars().first()
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    new_user = models.User(
        username=user.username,
        email=user.email,
    )

    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return new_user


# partial update user - PATCH call
@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    user_update: UserUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    # Step 1: Check if user exists or not and exit if not
    result = await db.execute(select(models.User).where(models.User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Step 2: if user exists, username is not None and updated username != current username, then check for the updated username uniqueness in the db
    if user_update.username is not None and user_update.username != user.username:
        result = await db.execute(
            select(models.User).where(models.User.username == user_update.username),
        )
        existing_user = result.scalars().first()  # if existing_user is not None, then it means an user already exists with that username, throw an exception!!
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already exists",
            )

    # Step 2: if user exists, email is not None and updated email != current email, then check for the updated email uniqueness in the db
    if user_update.email is not None and user_update.email != user.email:
        result = await db.execute(
            select(models.User).where(models.User.email == user_update.email),
        )
        existing_email = result.scalars().first()  # if existing_email is not None, then it means an user already exists with that email, throw an exception!!
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered",
            )

    # Step 4: if everything's correct upto now, then update the user with the updated data - another way to do PATCH updates :) (other onse is:'model_dump' method )
    if user_update.username is not None:
        user.username = user_update.username
    if user_update.email is not None:
        user.email = user_update.email
    if user_update.image_file is not None:
        user.image_file = user_update.image_file

    await db.commit()
    await db.refresh(user)
    return user


# delete route - cascade delete so that user posts are also deleted on user deletes
@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(user_id: int, db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(select(models.User).where(models.User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    await db.delete(user)
    await db.commit()


# get a user by id route
@router.get("/{user_id}", response_model=UserResponse, status_code=status.HTTP_200_OK)
async def get_user_by_id_(
    user_id: int, db: Annotated[AsyncSession, Depends(get_db)]
):  # dependency injection -> fast api automatically handles the db connection before this fn call on this endpoint
    result = await db.execute(select(models.User).where(models.User.id == user_id))

    existing_user = result.scalars().first()  # get the first result / user object from the databse if there's a match otherwise would return 'None'

    if existing_user:
        return existing_user
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")


# Get all posts of a user
@router.get(
    "/{user_id}/posts",
    response_model=list[PostResponse],
    status_code=status.HTTP_200_OK,
)
async def get_posts_by_user(
    user_id: int, db: Annotated[AsyncSession, Depends(get_db)]
):  # dependency injection -> fast api automatically handles the db connection before this fn call on this endpoint
    # step 1: find the user data
    user_result = await db.execute(
        select(models.User)
        .options(
            selectinload(models.Post.author)
        )  # selectinload(models.Post.author) : for eager loading relationships
        .where(models.User.id == user_id)
        .order_by(
            models.Post.date_posted.desc()
        )  # order by date_posted in descending order - newest first
    )
    user = user_result.scalars().first()

    # Step 2: if user not found, raise the exception and exit
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User Not found"
        )

    # Step 3: User found -> found all the posts related to this user by matching with 'user_id'
    posts_result = await db.execute(
        select(models.Post)
        .options(
            selectinload(models.Post.author)
        )  # selectinload(models.Post.author) : for eager loading relationships
        .where(models.Post.user_id == user_id)
    )
    posts = posts_result.scalars().all()  # return all the results
    return posts
