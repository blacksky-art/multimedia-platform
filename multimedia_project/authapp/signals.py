from django.db.models.signals import post_save, m2m_changed
from django.dispatch import receiver
from django.contrib.auth import get_user_model
from mediaapp.models import MediaCollection, MediaFile

User = get_user_model()


@receiver(post_save, sender=User)
def create_user_favorites_collection(sender, instance, created, **kwargs):
    """
    Automatically create a favorites collection when a new user is created.
    """
    if created:
        MediaCollection.objects.create(
            user=instance,
            title=f"{instance.username}'s Favorites",
            description="Automatically created collection for your favorite media files",
            collection_type="favorites",
            is_default=True
        )


@receiver(m2m_changed, sender=MediaFile.favourites.through)
def update_favorites_collection(sender, instance, action, pk_set, **kwargs):
    """
    Automatically update the user's favorites collection when they favourite/unfavourite media.
    """
    if action in ['post_add', 'post_remove']:
        # Get all users who were affected by this change
        users_affected = set()
        if pk_set:  # pk_set contains the user IDs that were added/removed
            users_affected.update(pk_set)

        for user_id in users_affected:
            try:
                user = User.objects.get(pk=user_id)
                media_file = instance

                # Get or create the user's favorites collection
                favorites_collection, created = MediaCollection.objects.get_or_create(
                    user=user,
                    collection_type='favorites',
                    is_default=True,
                    defaults={
                        'title': f"{user.username}'s Favorites",
                        'description': "Automatically created collection for your favorite media files"
                    }
                )

                if action == 'post_add':
                    # Add media to favorites collection if not already there
                    if media_file not in favorites_collection.media_files.all():
                        favorites_collection.media_files.add(media_file)
                elif action == 'post_remove':
                    # Remove media from favorites collection
                    favorites_collection.media_files.remove(media_file)

            except User.DoesNotExist:
                pass  # User doesn't exist, skip
