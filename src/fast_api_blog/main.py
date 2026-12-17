from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from fast_api_blog.schemas import PostCreate, PostResponse

app = FastAPI()


posts: list[dict] = [
    {
        "id": 1,
        "author": "Corey Schafer",
        "title": "FastAPI is Awesome",
        "content": "This framework is really easy to use and super fast.",
        "date_posted": "April 20, 2025",
    },
    {
        "id": 2,
        "author": "Jane Doe",
        "title": "Python is Great for Web Development",
        "content": "Python is a great language for web development, and FastAPI makes it even better!",
        "date_posted": "April 21, 2025",
    },
]


# @app.get("/")
# def home():
#     return {"message": "hello world"}


@app.get("/", include_in_schema=False)
@app.get("/posts", include_in_schema=False)
def home():
    return {"posts": posts}


# Get all posts route
# @app.get("/api/posts", response_model=PostResponse)  -- can be done this way too to define the schema
@app.get("/api/posts")
def get_posts() -> list[PostResponse]:
    return posts


# Get a single post route
@app.get("/api/posts/{post_id}", response_model=PostResponse)
def get_post(post_id: int):
    for post in posts:
        if post.get("id") == post_id:
            # return JSONResponse(status_code=status.HTTP_200_OK, content=post)
            return post  # automatically defaults to a 200 OK JSON response
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post Not found")
    # return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content="Post not found")


# Create a new post route
@app.post(
    "/api/posts", response_model=PostResponse, status_code=status.HTTP_201_CREATED
)
def create_post(post: PostCreate):
    # generating the new id
    new_id = max(p["id"] for p in posts) + 1 if posts else 1

    # generating the new post
    new_post = {
        "id": new_id,
        "author": post.author,
        "title": post.title,
        "content": post.content,
        "date_posted": "April 23, 2025",
    }

    posts.append(new_post)
    return new_post


@app.exception_handler(RequestValidationError)
def validation_exception_handler(request: Request, exception: RequestValidationError):
    if request.url.path.startswith("/api"):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": exception.errors()},
        )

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
