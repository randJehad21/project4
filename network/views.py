from django.contrib.auth import authenticate, login, logout
from django.db import IntegrityError
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import render
from django.urls import reverse

from .models import User, Post, Follow, Like
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import render, redirect

from django.views.decorators.csrf import csrf_exempt
import json
def index(request):
    posts = Post.objects.all().order_by("-timestamp")

    paginator = Paginator(posts, 10)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    liked_posts = []
    if request.user.is_authenticated:
        liked_posts = Like.objects.filter(
            user=request.user
        ).values_list("post_id", flat=True)

    return render(request, "network/index.html", {
        "page_obj": page_obj,
        "liked_posts": liked_posts
    })


@login_required
def new_post(request):
    if request.method == "POST":
        content = request.POST["content"]

        if content.strip() == "":
            return redirect("index")

        Post.objects.create(
            author=request.user,
            content=content
        )
        return redirect("index")


def login_view(request):
    if request.method == "POST":

        # Attempt to sign user in
        username = request.POST["username"]
        password = request.POST["password"]
        user = authenticate(request, username=username, password=password)

        # Check if authentication successful
        if user is not None:
            login(request, user)
            return HttpResponseRedirect(reverse("index"))
        else:
            return render(request, "network/login.html", {
                "message": "Invalid username and/or password."
            })
    else:
        return render(request, "network/login.html")


def logout_view(request):
    logout(request)
    return HttpResponseRedirect(reverse("index"))


def register(request):
    if request.method == "POST":
        username = request.POST["username"]
        email = request.POST["email"]

        # Ensure password matches confirmation
        password = request.POST["password"]
        confirmation = request.POST["confirmation"]
        if password != confirmation:
            return render(request, "network/register.html", {
                "message": "Passwords must match."
            })

        # Attempt to create new user
        try:
            user = User.objects.create_user(username, email, password)
            user.save()
        except IntegrityError:
            return render(request, "network/register.html", {
                "message": "Username already taken."
            })
        login(request, user)
        return HttpResponseRedirect(reverse("index"))
    else:
        return render(request, "network/register.html")


def profile(request, username):
    profile_user = User.objects.get(username=username)

    posts = Post.objects.filter(author=profile_user).order_by("-timestamp")

    followers_count = Follow.objects.filter(following=profile_user).count()
    following_count = Follow.objects.filter(follower=profile_user).count()

    is_following = False
    if request.user.is_authenticated and request.user != profile_user:
        is_following = Follow.objects.filter(
            follower=request.user,
            following=profile_user
        ).exists()

    return render(request, "network/profile.html", {
        "profile_user": profile_user,
        "posts": posts,
        "followers_count": followers_count,
        "following_count": following_count,
        "is_following": is_following
    })


@login_required
def toggle_follow(request, username):
    user_to_follow = User.objects.get(username=username)

    if request.user == user_to_follow:
        return redirect("profile", username=username)

    follow = Follow.objects.filter(
        follower=request.user,
        following=user_to_follow
    )

    if follow.exists():
        follow.delete()
    else:
        Follow.objects.create(
            follower=request.user,
            following=user_to_follow
        )

    return redirect("profile", username=username)


@login_required
def following(request):
    # Get users that the current user follows
    following_users = Follow.objects.filter(
        follower=request.user
    ).values_list("following", flat=True)

    # Get posts from those users
    posts = Post.objects.filter(
        author__in=following_users
    ).order_by("-timestamp")

    paginator = Paginator(posts, 10)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(request, "network/following.html", {
        "page_obj": page_obj
    })

@login_required
def edit_post(request, post_id):
    try:
        post = Post.objects.get(pk=post_id)
    except Post.DoesNotExist:
        return JsonResponse({"error": "Post not found."}, status=404)

    if post.author != request.user:
        return JsonResponse({"error": "Unauthorized."}, status=403)

    if request.method == "PUT":
        data = json.loads(request.body)
        content = data.get("content", "").strip()

        if content == "":
            return JsonResponse({"error": "Content cannot be empty."}, status=400)

        post.content = content
        post.save()

        return JsonResponse({"message": "Post updated successfully.", "content": post.content})

    return JsonResponse({"error": "PUT request required."}, status=400)


@login_required
def like_post(request, post_id):
    try:
        post = Post.objects.get(pk=post_id)
    except Post.DoesNotExist:
        return JsonResponse({"error": "Post not found."}, status=404)

    if request.method == "PUT":
        # Check if user already liked the post
        like = post.likes.filter(user=request.user)

        if like.exists():
            like.delete()
            liked = False
        else:
            post.likes.create(user=request.user)
            liked = True

        return JsonResponse({
            "liked": liked,
            "likes_count": post.likes.count()
        })

    return JsonResponse({"error": "PUT request required."}, status=400)

@login_required
@csrf_exempt
def delete_post(request, post_id):
    if request.method != "DELETE":
        return JsonResponse({"error": "Invalid request method."}, status=400)

    try:
        post = Post.objects.get(pk=post_id)
    except Post.DoesNotExist:
        return JsonResponse({"error": "Post not found."}, status=404)

    if request.user != post.author:
        return JsonResponse({"error": "You cannot delete this post."}, status=403)

    post.delete()
    return JsonResponse({"message": "Post deleted successfully."})
