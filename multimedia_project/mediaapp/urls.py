from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    MediaFileViewSet,
    MediaCollectionViewSet,
    user_profile,
    user_collection_history,
    recommended_media,
    add_to_favourites,
    remove_from_favourites,
    user_favorites_collection,
    toggle_favorite,
    smart_recommendations,
    user_collections,
    create_user_collection,
    admin_collections,
    media_progress,
    ratings_list_create,
    comments_list_create,
)

router = DefaultRouter()
router.register(r'media', MediaFileViewSet, basename="media")
router.register(r'collections', MediaCollectionViewSet, basename="collections")

urlpatterns = [
    path("", include(router.urls)),
    path("profile/", user_profile, name="user-profile"),
    path("user-collection-history/", user_collection_history, name="user-collection-history"),
    path("recommended/", recommended_media, name="recommended-media"),
    path("media/<int:media_id>/favourite/", add_to_favourites, name="add-to-favourites"),
    path("media/<int:media_id>/unfavourite/", remove_from_favourites, name="remove-from-favourites"),
    path('media/<int:pk>/progress/', media_progress, name='media-progress'),
    path("user/favorites/", user_favorites_collection, name="user-favorites-collection"),
    path("media/<int:media_id>/toggle-favorite/", toggle_favorite, name="toggle-favorite"),
    path("user/smart-recommendations/", smart_recommendations, name="smart-recommendations"),
    path("user/collections/", user_collections, name="user-collections"),
    path("user/collections/create/", create_user_collection, name="create-user-collection"),
    path("admin/collections/", admin_collections, name="admin-collections"),
    path("media/<int:media_id>/ratings/", ratings_list_create, name="media-ratings"),
    path("media/<int:media_id>/comments/", comments_list_create, name="media-comments"),
]
