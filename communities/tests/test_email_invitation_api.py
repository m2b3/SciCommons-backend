from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.signing import TimestampSigner
from django.test import TestCase

from communities.api_invitation import (
    respond_to_email_invitation,
    send_invitations_to_unregistered_users,
)
from communities.models import Community, Invitation
from communities.schemas import InvitationResponseRequest, SendInvitationsPayload

User = get_user_model()


class EmailInvitationApiTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username="admin", email="admin@example.com", password="password123")
        self.user = User.objects.create_user(username="invitee", email="invitee@example.com", password="password123")
        self.first = self.create_community("First Community")
        self.second = self.create_community("Second Community")

    def create_community(self, name):
        community = Community.objects.create(name=name)
        community.members.add(self.admin)
        community.admins.add(self.admin)
        return community

    def send_invitation(self, community):
        """Invite the user by email and return the token from the emailed link."""
        payload = SendInvitationsPayload(emails=[self.user.email], subject="Invitation", body="Join us")
        with patch("communities.api_invitation.send_email_task.delay") as send_email:
            status, _ = send_invitations_to_unregistered_users(SimpleNamespace(auth=self.admin), community.id, payload)
        self.assertEqual(status, 200)
        return send_email.call_args.kwargs["context"]["referral_link"].rsplit("/", 1)[-1]

    def respond(self, token, action):
        return respond_to_email_invitation(SimpleNamespace(auth=None), token, InvitationResponseRequest(action=action))

    def invitation_status(self, community):
        return Invitation.objects.get(community=community, email=self.user.email).status

    def test_accept_joins_the_community_in_the_link(self):
        self.send_invitation(self.first)
        token = self.send_invitation(self.second)

        status, _ = self.respond(token, "accept")

        self.assertEqual(status, 200)
        self.assertTrue(self.second.is_member(self.user))
        self.assertFalse(self.first.is_member(self.user))
        self.assertEqual(self.invitation_status(self.second), Invitation.ACCEPTED)
        self.assertEqual(self.invitation_status(self.first), Invitation.PENDING)

    def test_reject_only_rejects_the_invitation_in_the_link(self):
        self.send_invitation(self.first)
        token = self.send_invitation(self.second)

        status, _ = self.respond(token, "reject")

        self.assertEqual(status, 200)
        self.assertEqual(self.invitation_status(self.second), Invitation.REJECTED)
        self.assertEqual(self.invitation_status(self.first), Invitation.PENDING)

    def test_used_link_does_not_answer_another_invitation(self):
        token = self.send_invitation(self.first)
        self.send_invitation(self.second)
        self.respond(token, "accept")

        status, response = self.respond(token, "accept")

        self.assertEqual(status, 400)
        self.assertEqual(response["message"], "You have already accepted the invitation.")
        self.assertFalse(self.second.is_member(self.user))
        self.assertEqual(self.invitation_status(self.second), Invitation.PENDING)

    def test_link_sent_before_the_token_had_an_invitation_id_still_works(self):
        Invitation.objects.create(community=self.first, email=self.user.email)

        status, _ = self.respond(TimestampSigner().sign(self.user.email), "accept")

        self.assertEqual(status, 200)
        self.assertTrue(self.first.is_member(self.user))
