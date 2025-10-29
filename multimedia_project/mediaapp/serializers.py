from rest_framework import serializers
from .models import MediaFile, MediaCollection, MediaAccess, Rating, Comment
from rest_framework.exceptions import ValidationError


class MediaFileSerializer(serializers.ModelSerializer):
    favourites = serializers.SerializerMethodField()
    user = serializers.StringRelatedField(read_only=True)  # show username instead of ID
    file = serializers.SerializerMethodField()
    get_embed_url = serializers.SerializerMethodField()
    average_rating = serializers.SerializerMethodField()

    class Meta:
        model = MediaFile
        fields = [
            "id",
            "title",
            "description",
            "media_type",
            "file",
            "url",
            "uploaded_at",
            "user",
            "favourites",
            "get_embed_url",
            "average_rating",
        ]

    def get_file(self, obj):
        request = self.context.get("request")
        if obj.file and request:
            return request.build_absolute_uri(obj.file.url)
        return None

    def get_favourites(self, obj):
        request = self.context.get("request")
        if request and request.user and request.user.is_authenticated:
            return obj.favourites.filter(id=request.user.id).exists()
        return False

    def get_get_embed_url(self, obj):
        return obj.get_embed_url()

    def get_average_rating(self, obj):
        from django.db.models import Avg
        avg = obj.rating_set.aggregate(Avg('rating'))['rating__avg']
        return round(avg, 1) if avg else 0


class MediaCollectionSerializer(serializers.ModelSerializer):
    media_files = MediaFileSerializer(many=True, read_only=True)
    media_files_count = serializers.SerializerMethodField()

    class Meta:
        model = MediaCollection
        fields = [
            "id",
            "title",
            "description",
            "category",
            "collection_type",
            "is_default",
            "thumbnail",
            "created_at",
            "media_files",   # nested files here
            "media_files_count",
        ]

    def get_media_files_count(self, obj):
        return obj.media_files.count()

    def validate(self, data):
        """
        Validate the entire serializer data to prevent unauthorized modifications
        to favorites collections
        """
        request = self.context.get('request')
        if not request:
            return data

        # Get the instance if this is an update operation
        instance = self.instance

        # Check if this is a favorites collection
        if instance and instance.collection_type == 'favorites' and instance.is_default:
            # Prevent changing critical fields of favorites collections
            if 'collection_type' in data and data['collection_type'] != 'favorites':
                raise ValidationError("Cannot change collection type of favorites collections")

            if 'user' in data and data['user'] != instance.user:
                raise ValidationError("Cannot change owner of favorites collections")

            # Prevent changing title and description of favorites collections
            if 'title' in data and data['title'] != instance.title:
                raise ValidationError("Cannot change title of favorites collections")

            if 'description' in data and data['description'] != instance.description:
                raise ValidationError("Cannot change description of favorites collections")

        # For new collections, prevent creating favorites collections manually
        if not instance and data.get('collection_type') == 'favorites':
            raise ValidationError("Cannot manually create favorites collections")

        return data

    def validate_collection_type(self, value):
        """
        Validate collection_type field
        """
        if value == 'favorites' and self.instance and self.instance.collection_type != 'favorites':
            raise ValidationError("Cannot change collection type to favorites")
        return value

    def validate_user(self, value):
        """
        Validate user field - prevent changing ownership of favorites collections
        """
        if self.instance and self.instance.collection_type == 'favorites' and self.instance.is_default:
            if value != self.instance.user:
                raise ValidationError("Cannot change owner of favorites collections")
        return value
class MediaProgressSerializer(serializers.ModelSerializer):
    class Meta:
        model = MediaAccess
        fields = ['last_page']


class RatingSerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = Rating
        fields = ['id', 'user', 'rating', 'created_at']
        read_only_fields = ['id', 'user', 'created_at']


class CommentSerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = Comment
        fields = ['id', 'user', 'comment', 'created_at']
        read_only_fields = ['id', 'user', 'created_at']
