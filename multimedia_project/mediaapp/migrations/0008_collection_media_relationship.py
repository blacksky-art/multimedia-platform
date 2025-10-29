# Generated manually for favourites collection implementation

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('mediaapp', '0007_remove_mediafile_collection_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # First, fix the user field to be non-nullable
        migrations.AlterField(
            model_name='mediacollection',
            name='user',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL),
        ),

        # Create the CollectionMedia through model
        migrations.CreateModel(
            name='CollectionMedia',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('date_added', models.DateTimeField(auto_now_add=True)),
                ('collection', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='mediaapp.mediacollection')),
                ('media_file', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='mediaapp.mediafile')),
            ],
            options={
                'unique_together': {('collection', 'media_file')},
                'ordering': ['date_added'],
            },
        ),

        # Add the many-to-many field to MediaCollection
        migrations.AddField(
            model_name='mediacollection',
            name='media_files',
            field=models.ManyToManyField(
                blank=True,
                related_name='collections',
                through='mediaapp.CollectionMedia',
                to='mediaapp.mediafile'
            ),
        ),
    ]
