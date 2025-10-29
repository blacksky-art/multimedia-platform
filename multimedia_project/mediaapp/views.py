from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.utils import timezone
from django.db.models import Avg

from .models import MediaFile, MediaCollection, MediaAccess, Rating, Comment
from .serializers import MediaFileSerializer, MediaCollectionSerializer, MediaProgressSerializer, RatingSerializer, CommentSerializer


# ----------------- MEDIA FILES -----------------
class MediaFileViewSet(viewsets.ModelViewSet):
    queryset = MediaFile.objects.all().order_by('-uploaded_at')
    serializer_class = MediaFileSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        # Removed collection filtering since MediaFile doesn't have collection field
        return queryset

    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            return [AllowAny()]  # anyone can browse
        return [IsAdminUser()]  # only admin can upload/edit/delete

    def create(self, request, *args, **kwargs):
        files = request.FILES.getlist("files")
        media_objs = []
        media_type = request.data.get("media_type")
        title = request.data.get("title")
        description = request.data.get("description")
        url = request.data.get("url")

        # External URL only
        if url and not files:
            media_obj = MediaFile.objects.create(
                user=request.user,
                title=title or "External Media",
                description=description,
                media_type=media_type,
                url=url,
            )
            serializer = self.get_serializer(media_obj)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        # No files provided
        if not files:
            return Response({"detail": "No files provided."}, status=status.HTTP_400_BAD_REQUEST)

        # Multiple file uploads
        for file in files:
            media_obj = MediaFile.objects.create(
                user=request.user,
                title=title or file.name,
                description=description,
                media_type=media_type,
                file=file,
            )
            media_objs.append(media_obj)

        serializer = self.get_serializer(media_objs, many=True)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.user == request.user or request.user.is_staff:
            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)
        else:
            return Response(
                {"detail": "Not authorized to delete this media."},
                status=status.HTTP_403_FORBIDDEN
            )


# ----------------- MEDIA COLLECTIONS -----------------
class MediaCollectionViewSet(viewsets.ModelViewSet):
    queryset = MediaCollection.objects.all().order_by('-created_at')
    serializer_class = MediaCollectionSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        # Filter by user for non-admin users
        if not self.request.user.is_staff:
            queryset = queryset.filter(user=self.request.user)
        return queryset

    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            return [AllowAny()]  # anyone can view
        return [IsAuthenticated()]  # authenticated users can create/update/delete their own

    def perform_create(self, serializer):
        # Automatically set the user for new collections
        serializer.save(user=self.request.user)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()

        # Prevent deletion of favorites collections by non-owners
        if instance.collection_type == 'favorites' and instance.is_default:
            if instance.user != request.user:
                return Response(
                    {"detail": "Cannot delete another user's favorites collection."},
                    status=status.HTTP_403_FORBIDDEN
                )
            # Only allow owners to delete their own favorites collection
            if instance.user != request.user:
                return Response(
                    {"detail": "Not authorized to delete this favorites collection."},
                    status=status.HTTP_403_FORBIDDEN
                )

        if instance.user == request.user or request.user.is_staff:
            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)
        else:
            return Response(
                {"detail": "Not authorized to delete this collection."},
                status=status.HTTP_403_FORBIDDEN
            )


# ----------------- USER COLLECTION HISTORY -----------------
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def user_collection_history(request):
    """Return media accessed by this user in reverse chronological order"""
    accesses = MediaAccess.objects.filter(user=request.user).select_related("media_file").order_by('-last_accessed')
    media_list = [a.media_file for a in accesses]
    serializer = MediaFileSerializer(media_list, many=True, context={'request': request})
    return Response(serializer.data)


# ----------------- MEDIA DETAIL & ACCESS TRACKING -----------------
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def media_detail(request, media_id):
    """Return media details and track user access"""
    try:
        media = MediaFile.objects.get(pk=media_id)
    except MediaFile.DoesNotExist:
        return Response({"detail": "Media not found."}, status=status.HTTP_404_NOT_FOUND)

    # Track user access
    MediaAccess.objects.update_or_create(
        user=request.user,
        media_file=media,
        defaults={"last_accessed": timezone.now()}
    )

    serializer = MediaFileSerializer(media, context={'request': request})
    return Response(serializer.data)


# ----------------- USER PROFILE -----------------
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_profile(request):
    """Simple user profile endpoint"""
    user = request.user
    profile_data = {
        "email": user.email,
        "username": user.username,
        "bio": getattr(user, "bio", ""),
        "profile_pic": request.build_absolute_uri(user.profile_pic.url) if getattr(user, "profile_pic", None) else None,
        "posts_count": getattr(user, "posts_count", 0),
        "followers_count": getattr(user, "followers_count", 0),
        "following_count": getattr(user, "following_count", 0),
    }
    return Response(profile_data)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def recommended_media(request):
    """Recommend media based on media types of last viewed items"""
    accesses = MediaAccess.objects.filter(user=request.user).select_related("media_file").order_by('-last_accessed')[:5]

    # Get media types from viewed media files
    media_types = set()
    for access in accesses:
        media_types.add(access.media_file.media_type)

    # If no media types found, return empty list
    if not media_types:
        return Response([])

    # Get recommendations based on media types, excluding already viewed media
    recs = MediaFile.objects.filter(
        media_type__in=media_types
    ).exclude(mediaaccess__user=request.user).distinct()[:10]

    serializer = MediaFileSerializer(recs, many=True, context={'request': request})
    return Response(serializer.data)


# ----------------- FAVOURITES FUNCTIONALITY -----------------
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def add_to_favourites(request, media_id):
    """Add media to user's favourites and favourites collection"""
    try:
        media = MediaFile.objects.get(pk=media_id)
    except MediaFile.DoesNotExist:
        return Response({"detail": "Media not found."}, status=status.HTTP_404_NOT_FOUND)

    # Add to user's favourites
    media.favourites.add(request.user)

    # Add to user's favourites collection
    try:
        favorites_collection = MediaCollection.objects.get(
            user=request.user,
            collection_type='favorites',
            is_default=True
        )
        # Add media to the favourites collection if not already there
        if media not in favorites_collection.media_files.all():
            favorites_collection.media_files.add(media)
    except MediaCollection.DoesNotExist:
        # Create favourites collection if it doesn't exist
        favorites_collection = MediaCollection.objects.create(
            user=request.user,
            title=f"{request.user.username}'s Favorites",
            description="Automatically created collection for your favorite media files",
            collection_type="favorites",
            is_default=True
        )
        favorites_collection.media_files.add(media)

    return Response({"detail": "Added to favourites."}, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def remove_from_favourites(request, media_id):
    """Remove media from user's favourites and favourites collection"""
    try:
        media = MediaFile.objects.get(pk=media_id)
    except MediaFile.DoesNotExist:
        return Response({"detail": "Media not found."}, status=status.HTTP_404_NOT_FOUND)

    # Remove from user's favourites
    media.favourites.remove(request.user)

    # Remove from user's favourites collection
    try:
        favorites_collection = MediaCollection.objects.get(
            user=request.user,
            collection_type='favorites',
            is_default=True
        )
        favorites_collection.media_files.remove(media)
    except MediaCollection.DoesNotExist:
        pass  # Collection doesn't exist, nothing to remove

    return Response({"detail": "Removed from favourites."}, status=status.HTTP_200_OK)


# ----------------- USER FAVORITES COLLECTION -----------------
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def user_favorites_collection(request):
    """Get user's favorites collection with all favorite media"""
    try:
        favorites_collection = MediaCollection.objects.get(
            user=request.user,
            collection_type='favorites',
            is_default=True
        )
    except MediaCollection.DoesNotExist:
        return Response({"detail": "Favorites collection not found."}, status=status.HTTP_404_NOT_FOUND)

    # Return the collection with its associated media files
    serializer = MediaCollectionSerializer(favorites_collection, context={'request': request})
    return Response(serializer.data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def toggle_favorite(request, media_id):
    """Toggle favorite status for a media file"""
    try:
        media = MediaFile.objects.get(pk=media_id)
    except MediaFile.DoesNotExist:
        return Response({"detail": "Media not found."}, status=status.HTTP_404_NOT_FOUND)

    if request.user in media.favourites.all():
        # Remove from favorites
        media.favourites.remove(request.user)
        return Response({"detail": "Removed from favorites.", "is_favorite": False}, status=status.HTTP_200_OK)
    else:
        # Add to favorites
        media.favourites.add(request.user)
        return Response({"detail": "Added to favorites.", "is_favorite": True}, status=status.HTTP_200_OK)


# ----------------- ENHANCED RECOMMENDATIONS -----------------
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def smart_recommendations(request):
    """Smart recommendations based on user favorites and similar users"""
    user = request.user

    # Get user's favorite media
    favorite_media = MediaFile.objects.filter(favourites=user)

    if not favorite_media:
        # If no favorites, fall back to basic recommendations
        return basic_recommendations(request)

    # Get media types from user's favorites
    favorite_types = set(media.media_type for media in favorite_media)

    # Find users who liked similar content
    similar_users = set()
    for media in favorite_media:
        similar_users.update(media.favourites.exclude(pk=user.pk))

    # Get recommendations from similar users' favorites
    similar_user_favorites = MediaFile.objects.filter(
        favourites__in=similar_users
    ).exclude(
        favourites=user  # Exclude already favorited
    ).distinct()

    # Score recommendations based on similarity
    recommendations = {}
    for media in similar_user_favorites:
        score = 0

        # Bonus for matching media types
        if media.media_type in favorite_types:
            score += 3

        # Bonus for popular items (liked by many similar users)
        popularity_score = media.favourites.count()
        score += min(popularity_score, 5)  # Cap at 5

        if score > 0:
            recommendations[media.id] = {
                'media': media,
                'score': score
            }

    # Sort by score and return top recommendations
    sorted_recommendations = sorted(recommendations.items(), key=lambda x: x[1]['score'], reverse=True)
    top_recommendations = [item[1]['media'] for item in sorted_recommendations[:10]]

    serializer = MediaFileSerializer(top_recommendations, many=True, context={'request': request})
    return Response(serializer.data)


def basic_recommendations(request):
    """Basic recommendations when user has no favorites"""
    accesses = MediaAccess.objects.filter(user=request.user).select_related("media_file").order_by('-last_accessed')[:5]

    media_types = set()
    for access in accesses:
        media_types.add(access.media_file.media_type)

    if not media_types:
        return Response([])

    recs = MediaFile.objects.filter(
        media_type__in=media_types
    ).exclude(mediaaccess__user=request.user).distinct()[:10]

    serializer = MediaFileSerializer(recs, many=True, context={'request': request})
    return Response(serializer.data)


# ----------------- USER COLLECTIONS MANAGEMENT -----------------
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def user_collections(request):
    """Get all collections for the authenticated user"""
    collections = MediaCollection.objects.filter(user=request.user).order_by('-created_at')
    serializer = MediaCollectionSerializer(collections, many=True, context={'request': request})
    return Response(serializer.data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def create_user_collection(request):
    """Create a new collection for the user"""
    title = request.data.get('title')
    description = request.data.get('description', '')
    category = request.data.get('category', '')

    if not title:
        return Response({"detail": "Title is required."}, status=status.HTTP_400_BAD_REQUEST)

    collection = MediaCollection.objects.create(
        user=request.user,
        title=title,
        description=description,
        category=category,
        collection_type='custom'
    )

    serializer = MediaCollectionSerializer(collection, context={'request': request})
    return Response(serializer.data, status=status.HTTP_201_CREATED)


# ----------------- ADMIN COLLECTIONS MANAGEMENT -----------------
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def admin_collections(request):
    """Get all collections created by admin users"""
    if not request.user.is_staff:
        return Response(
            {"detail": "Not authorized to view admin collections."},
            status=status.HTTP_403_FORBIDDEN
        )

    # Get all collections created by admin users (users with role='admin')
    admin_collections = MediaCollection.objects.filter(
        user__role='admin'
    ).order_by('-created_at')

    serializer = MediaCollectionSerializer(admin_collections, many=True, context={'request': request})
    return Response(serializer.data)


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def media_progress(request, pk):
    user = request.user
    try:
        media = MediaFile.objects.get(pk=pk)
    except MediaFile.DoesNotExist:
        return Response({"detail": "Media not found."}, status=status.HTTP_404_NOT_FOUND)

    access, created = MediaAccess.objects.get_or_create(user=user, media_file=media)

    if request.method == 'GET':
        serializer = MediaProgressSerializer(access)
        return Response(serializer.data)

    if request.method == 'POST':
        last_page = request.data.get('last_page')
        if not last_page or int(last_page) < 1:
            return Response({"detail": "Invalid page number."}, status=status.HTTP_400_BAD_REQUEST)
        access.last_page = int(last_page)
        access.save()
        serializer = MediaProgressSerializer(access)
        return Response(serializer.data)


# ----------------- RATINGS -----------------
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def ratings_list_create(request, media_id):
    """List and create/update ratings for a media file"""
    try:
        media = MediaFile.objects.get(pk=media_id)
    except MediaFile.DoesNotExist:
        return Response({"detail": "Media not found."}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        ratings = Rating.objects.filter(media_file=media)
        average_rating = ratings.aggregate(Avg('rating'))['rating__avg'] or 0
        user_rating_obj = ratings.filter(user=request.user).first()
        user_rating = user_rating_obj.rating if user_rating_obj else 0
        return Response({
            'average_rating': round(average_rating, 1),
            'user_rating': user_rating
        })

    if request.method == 'POST':
        # Check if user already rated this media
        existing_rating = Rating.objects.filter(user=request.user, media_file=media).first()
        if existing_rating:
            # Update existing rating
            existing_rating.rating = request.data.get('rating')
            existing_rating.save()
            serializer = RatingSerializer(existing_rating)
            return Response(serializer.data, status=status.HTTP_200_OK)

        # Create new rating
        serializer = RatingSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(user=request.user, media_file=media)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ----------------- COMMENTS -----------------
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def comments_list_create(request, media_id):
    """List and create comments for a media file"""
    try:
        media = MediaFile.objects.get(pk=media_id)
    except MediaFile.DoesNotExist:
        return Response({"detail": "Media not found."}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        comments = Comment.objects.filter(media_file=media).order_by('-created_at')
        serializer = CommentSerializer(comments, many=True)
        return Response(serializer.data)

    if request.method == 'POST':
        serializer = CommentSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(user=request.user, media_file=media)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
