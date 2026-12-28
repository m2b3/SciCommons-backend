from django.conf import settings
from django.db import migrations, models


def remove_duplicate_memberships(apps, schema_editor):
    """Keep the oldest membership of each user in each community."""
    Membership = apps.get_model("communities", "Membership")
    memberships = Membership.objects.using(schema_editor.connection.alias)
    older = memberships.filter(
        user=models.OuterRef("user"),
        community=models.OuterRef("community"),
        id__lt=models.OuterRef("id"),
    )
    memberships.filter(models.Exists(older)).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("communities", "0017_alter_communityarticle_status"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(remove_duplicate_memberships, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="membership",
            constraint=models.UniqueConstraint(
                fields=("user", "community"), name="unique_community_membership"
            ),
        ),
    ]
