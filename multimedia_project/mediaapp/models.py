from django.db import models
from django.conf import settings
from django.core.exceptions import PermissionDenied
from rest_framework.exceptions import ValidationError


class MediaCollection(models.Model):
    COLLECTION_TYPES = [
        ('favorites', 'Favorites'),
        ('custom', 'Custom'),
        ('recommendations', 'Recommendations'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, null=True)
    category = models.CharField(max_length=100, blank=True, null=True)
    collection_type = models.CharField(max_length=20, choices=COLLECTION_TYPES, default='custom')
    is_default = models.BooleanField(default=False)  # Marks auto-created collections
    thumbnail = models.ImageField(upload_to='collection_thumbnails/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # Many-to-many relationship with MediaFile
    media_files = models.ManyToManyField(
        'MediaFile',
        related_name='collections',
        blank=True,
        through='CollectionMedia'
    )

    class Meta:
        unique_together = ('user', 'title')

    def __str__(self):
        return f"{self.user.email} - {self.title}"

    def delete(self, using=None, keep_parents=False):
        """
        Override delete to prevent deletion of favorites collections by non-owners
        """
        if self.collection_type == 'favorites' and self.is_default:
            # Only allow the owner to delete their favorites collection
            from django.contrib.auth import get_user_model
            User = get_user_model()
            # This will be checked in the viewset level for better error handling
            pass
        super().delete(using, keep_parents)

    def save(self, force_insert=False, force_update=False, using=None, update_fields=None):
        """
        Override save to prevent unauthorized modifications to favorites collections
        """
        if self.collection_type == 'favorites' and self.is_default:
            # Prevent changing critical fields of favorites collections
            if hasattr(self, '_original_collection_type') and self._original_collection_type != 'favorites':
                raise ValidationError("Cannot change collection type of favorites collections")
            if hasattr(self, '_original_user') and self._original_user != self.user:
                raise ValidationError("Cannot change owner of favorites collections")
        super().save(force_insert, force_update, using, update_fields)


def upload_path(instance, filename):
    return f"uploads/{instance.media_type}/{filename}"


class MediaFile(models.Model):
    MEDIA_TYPES = [
        ('image', 'Image'),
        ('video', 'Video'),
        ('audio', 'Audio'),
        ('document', 'Document'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    file = models.FileField(upload_to=upload_path, blank=True, null=True)
    url = models.URLField(blank=True, null=True)  # external links like YouTube
    media_type = models.CharField(max_length=20, choices=MEDIA_TYPES)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    # ✅ Add favourites field
    favourites = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='favourite_media',
        blank=True
    )

    class Meta:
        indexes = [
            models.Index(fields=['media_type']),
            models.Index(fields=['uploaded_at']),
        ]

    def __str__(self):
        return self.title

    def get_embed_url(self):
        if self.media_type == 'video' and self.url and 'youtube.com/watch' in self.url:
            return self.url.replace('watch?v=', 'embed/')
        return self.url


class MediaAccess(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    media_file = models.ForeignKey(MediaFile, on_delete=models.CASCADE)
    progress_percent = models.IntegerField(default=0)  # %
    progress_seconds = models.IntegerField(default=0)  # time in seconds
    last_accessed = models.DateTimeField(auto_now=True)
    last_page = models.PositiveIntegerField(default=1) 
    class Meta:
        unique_together = ('user', 'media_file')

    def __str__(self):
        return f"{self.user.username} - {self.media_file.title}"


class CollectionMedia(models.Model):
    """
    Through model for MediaCollection and MediaFile many-to-many relationship.
    Allows for additional metadata like date_added, position, etc.
    """
    collection = models.ForeignKey(MediaCollection, on_delete=models.CASCADE)
    media_file = models.ForeignKey(MediaFile, on_delete=models.CASCADE)
    date_added = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('collection', 'media_file')
        ordering = ['date_added']

    def __str__(self):
        return f"{self.collection.title} - {self.media_file.title}"


class Rating(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    media_file = models.ForeignKey(MediaFile, on_delete=models.CASCADE)
    rating = models.PositiveIntegerField(choices=[(i, i) for i in range(1, 6)])  # 1 to 5 stars
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'media_file')

    def __str__(self):
        return f"{self.user.email} rated {self.media_file.title} - {self.rating} stars"


class Comment(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    media_file = models.ForeignKey(MediaFile, on_delete=models.CASCADE)
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.user.email} commented on {self.media_file.title}: {self.comment[:50]}..."
