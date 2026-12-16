import django.db.models.deletion
import django.utils.timezone
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('career_advising', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='GoogleCalendarConnection',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('google_email', models.EmailField(blank=True, max_length=254)),
                ('refresh_token', models.TextField()),
                ('connected_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('advisor', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='google_connection', to='career_advising.advisorprofile')),
            ],
        ),
    ]
