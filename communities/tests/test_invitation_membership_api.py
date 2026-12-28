from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.core.signing import TimestampSigner
from django.test import TestCase

from communities.api_invitation import (
    respond_to_email_invitation,
    respond_to_invitation,
)
from communities.members_api import manage_community_member
from communities.models import Community, Invitation, Membership
from communities.schemas import InvitationResponseRequest

User = get_user_model()


class InvitationMembershipApiTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username="admin", email="admin@example.com", password="password123")
        self.user = User.objects.create_user(username="member", email="member@example.com", password="password123")
        self.community = Community.objects.create(name="Test Community")
        self.community.members.add(self.admin)
        self.community.admins.add(self.admin)
        self.accept = InvitationResponseRequest(action="accept")

    def request_for(self, user):
        return SimpleNamespace(auth=user)

    def accept_invitation(self):
        invitation = Invitation.objects.create(community=self.community, username=self.user.username)
        return respond_to_invitation(self.request_for(self.user), invitation.id, self.accept)

    def accept_email_invitation(self):
        Invitation.objects.create(community=self.community, email=self.user.email)
        token = TimestampSigner().sign(self.user.email)
        return respond_to_email_invitation(self.request_for(None), token, self.accept)

    def assert_single_manageable_membership(self):
        self.assertEqual(
            Membership.objects.filter(user=self.user, community=self.community).count(),
            1,
        )
        status, _ = manage_community_member(self.request_for(self.admin), self.community.id, self.user.id, "remove")
        self.assertEqual(status, 200)
        self.assertFalse(self.community.is_member(self.user))

    def test_accept_adds_a_new_member(self):
        status, _ = self.accept_invitation()

        self.assertEqual(status, 200)
        self.assert_single_manageable_membership()

    def test_accept_as_an_existing_member_keeps_one_membership(self):
        self.community.members.add(self.user)

        status, _ = self.accept_invitation()

        self.assertEqual(status, 200)
        self.assert_single_manageable_membership()

    def test_email_accept_adds_a_new_member(self):
        status, _ = self.accept_email_invitation()

        self.assertEqual(status, 200)
        self.assert_single_manageable_membership()

    def test_email_accept_as_an_existing_member_keeps_one_membership(self):
        self.community.members.add(self.user)

        status, _ = self.accept_email_invitation()

        self.assertEqual(status, 200)
        self.assert_single_manageable_membership()
