from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, selectinload
from starlette.exceptions import HTTPException as StarletteHTTPException

from fast_api_blog import models
from fast_api_blog.database import Base, engine, get_db
from fast_api_blog.schemas import (
    PostCreate,
    PostResponse,
    PostUpdate,
    UserCreate,
    UserResponse,
    UserUpdate,
)

# Base.metadata.create_all(bind=engine) # synchronous way to create our DB tables, if not existing otherwise ignored (idempotent)


# asynchronous way to create our DB tables, if not existing otherwise ignored (idempotent)
@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    # Shutdown
    await engine.dispose()


app = FastAPI(lifespan=lifespan)

# app.mount("/static", StaticFiles(directory="static"), name="static")
MEDIA_DIR = Path(__file__).resolve().parent / "media"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")


# @app.get("/")
# def home():
#     return {"message": "hello world"}


@app.post("/api/users", response_model=UserResponse, status_code=status.HTTP_200_OK)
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
@app.patch("/api/users/{user_id}", response_model=UserResponse)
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
@app.delete("/api/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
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
@app.get(
    "/api/users/{user_id}", response_model=UserResponse, status_code=status.HTTP_200_OK
)
async def get_user_by_id_(
    user_id: int, db: Annotated[AsyncSession, Depends(get_db)]
):  # dependency injection -> fast api automatically handles the db connection before this fn call on this endpoint
    result = await db.execute(select(models.User).where(models.User.id == user_id))

    existing_user = result.scalars().first()  # get the first result / user object from the databse if there's a match otherwise would return 'None'

    if existing_user:
        return existing_user
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")


# Get all posts of a user
@app.get(
    "/api/users/{user_id}/posts",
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


# -------------------------------------------------------------------- POST ROUTES ---------------------------------------------------------------


# Get all posts route
# @app.get("/api/posts", response_model=PostResponse)  -- can be done this way too to define the schema
@app.get("/api/posts")
async def get_posts(db: Annotated[AsyncSession, Depends(get_db)]) -> list[PostResponse]:
    result = await db.execute(
        select(models.Post).options(
            selectinload(models.Post.author)
        )  # selectinload(models.Post.author) : for eager loading relationships
    )
    posts = result.scalars().all()

    return posts  # pyright: ignore[reportReturnType]


@app.get("/", include_in_schema=False)
@app.get("/posts", include_in_schema=False)
async def home(db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(
        select(models.Post).options(
            selectinload(models.Post.author)
        )  # selectinload(models.Post.author) : for eager loading relationships
    )
    posts = result.scalars().all()

    return posts


# only done a few routes as async (time constraint), but we can convert all routes as async
# Get a single post route
@app.get(
    "/api/posts/{post_id}", response_model=PostResponse, status_code=status.HTTP_200_OK
)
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
@app.post(
    "/api/posts", response_model=PostResponse, status_code=status.HTTP_201_CREATED
)
def create_post(post: PostCreate, db: Annotated[Session, Depends(get_db)]):
    # Step 1: Check whether the user / author of the posts exists
    result = db.execute(select(models.User).where(models.User.id == post.user_id))
    user = result.scalars().first()

    # Step 2: if not, throw an exceotion and exit
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Step 3: if user exists, generate the new post
    new_post = models.Post(
        title=post.title,
        content=post.content,
        user_id=post.user_id,
    )

    # Step 4: Add to db and refresh for updates
    db.add(new_post)
    db.commit()
    db.refresh(
        new_post, attribute_names="author"
    )  # attribute_names="author" : for eager loading relationships
    return new_post


# route to update post - PUT call
@app.put("/api/posts/{post_id}", response_model=PostResponse)
def update_post_full(
    post_id: int,
    post_data: PostCreate,  # used 'PostCreate' instead of 'PostUpdate' here, because in put whole object is updated so we need whole post object from the user, whereas in PUT call partial updates are done so we have optional field updates in 'PostUpdate'
    db: Annotated[Session, Depends(get_db)],
):
    result = db.execute(select(models.Post).where(models.Post.id == post_id))
    post = result.scalars().first()
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    if post_data.user_id != post.user_id:
        result = db.execute(
            select(models.User).where(models.User.id == post_data.user_id),
        )
        user = result.scalars().first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )

    post.title = post_data.title
    post.content = post_data.content
    post.user_id = post_data.user_id

    db.commit()
    db.refresh(
        post, attribute_names="author"
    )  # attribute_names="author" : for eager loading relationships
    return post


# partial post updates - PATCH call
@app.patch("/api/posts/{post_id}", response_model=PostResponse)
def update_post_partial(
    post_id: int,
    post_data: PostUpdate,
    db: Annotated[Session, Depends(get_db)],
):
    result = db.execute(select(models.Post).where(models.Post.id == post_id))
    post = result.scalars().first()
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    update_data = post_data.model_dump(  # update_data - returns a dict with key:value pair of data that needs to be updated
        exclude_unset=True  #  exclude_unset=True : only set those fields, which are provided by the client and leave rest to their ealier data, if exclude_unset=False and no updated data/field provided, then it would set the field to default value set in the schema i.e 'None' in this case
    )
    for field, value in update_data.items():
        setattr(post, field, value)  # dynamically sets each provided field in the post

    db.commit()
    db.refresh(
        post, attribute_names="auhor"
    )  # attribute_names="author" : for eager loading relationships
    return post


# route to delete post
@app.delete("/api/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(post_id: int, db: Annotated[Session, Depends(get_db)]):
    result = db.execute(select(models.Post).where(models.Post.id == post_id))
    post = result.scalars().first()
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    db.delete(post)
    db.commit()


# ------------------------------------------------------ General Exception Handlers routes ---------------------------------------------------------


@app.exception_handler(StarletteHTTPException)
async def general_http_exception_handler(
    request: Request,
    exception: StarletteHTTPException,
):
    if request.url.path.startswith("/api"):
        return await http_exception_handler(request, exception)

    # message = (
    #     exception.detail
    #     if exception.detail
    #     else "An error occurred. Please check your request and try again."
    # )

    # return templates.TemplateResponse(
    #     request,
    #     "error.html",
    #     {
    #         "status_code": exception.status_code,
    #         "title": exception.status_code,
    #         "message": message,
    #     },
    #     status_code=exception.status_code,
    # )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exception: RequestValidationError
):
    if request.url.path.startswith("/api"):
        # return JSONResponse(
        #     status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        #     content={"detail": exception.errors()},
        # )
        return await request_validation_exception_handler(request, exception)

    # return templates.TemplateResponse(
    #     request,
    #     "error.html",
    #     {
    #         "status_code": status.HTTP_422_UNPROCESSABLE_CONTENT,
    #         "title": status.HTTP_422_UNPROCESSABLE_CONTENT,
    #         "message": "Invalid request. Please check your input and try again.",
    #     },
    #     status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    # )
